import {
  SCHEMA_VERSION,
  SEED_ACCOUNTS,
  SEED_CATEGORIES,
  SEED_PLAN_GROUPS,
  STORAGE_KEY,
} from "@/lib/constants";
import type {
  Account,
  Budget,
  Category,
  CategoryType,
  CreateAccountInput,
  CreateCategoryInput,
  CreatePlanGroupInput,
  CreatePlanInput,
  CreateRecurringBillInput,
  CreateTransactionInput,
  DatabaseCounters,
  NgkosDatabaseSnapshot,
  Plan,
  PlanGroup,
  PlanLink,
  PlanLinkInput,
  RecurringBill,
  Transaction,
  TransactionFilter,
  UpdateAccountInput,
  UpdateCategoryInput,
  UpdatePlanGroupInput,
  UpdatePlanInput,
  UpdateRecurringBillInput,
  UpdateTransactionInput,
  UpsertBudgetInput,
} from "@/lib/types";
import {
  getNowTimestamp,
  isValidIsoDate,
  isValidMonthKey,
} from "@/lib/format";
import type { INgkosRepository } from "@/lib/storage/repository";

function clone<T>(value: T): T {
  return structuredClone(value);
}

function assertPositiveInt(value: number, label: string): void {
  if (!Number.isInteger(value) || value <= 0) {
    throw new Error(`${label} harus berupa bilangan bulat lebih dari 0.`);
  }
}

function assertNonNegativeInt(value: number, label: string): void {
  if (!Number.isInteger(value) || value < 0) {
    throw new Error(`${label} harus berupa bilangan bulat >= 0.`);
  }
}

function buildSeedSnapshot(): NgkosDatabaseSnapshot {
  const now = getNowTimestamp();

  const accounts: Account[] = SEED_ACCOUNTS.map((item, idx) => ({
    id: idx + 1,
    name: item.name,
    type: item.type,
    initial_balance: item.initial_balance,
    is_active: true,
    created_at: now,
  }));

  const categories: Category[] = SEED_CATEGORIES.map((item, idx) => ({
    id: idx + 1,
    name: item.name,
    type: item.type,
    is_active: true,
  }));

  const plan_groups: PlanGroup[] = SEED_PLAN_GROUPS.map((item, idx) => ({
    id: idx + 1,
    name: item.name,
    description: item.description,
    target_month: item.target_month,
    is_archived: item.is_archived,
    sort_order: item.sort_order,
    created_at: now,
    updated_at: now,
  }));

  return {
    version: SCHEMA_VERSION,
    exported_at: now,
    counters: {
      accounts: accounts.length,
      categories: categories.length,
      transactions: 0,
      budgets: 0,
      recurring_bills: 0,
      plan_groups: plan_groups.length,
      plans: 0,
      plan_links: 0,
    },
    accounts,
    categories,
    transactions: [],
    budgets: [],
    recurring_bills: [],
    plan_groups,
    plans: [],
    plan_links: [],
  };
}

function computeMaxId(rows: readonly { id: number }[]): number {
  let max = 0;
  for (const row of rows) {
    if (row.id > max) max = row.id;
  }
  return max;
}

function normalizeSnapshot(raw: unknown): NgkosDatabaseSnapshot {
  if (typeof raw !== "object" || raw === null) {
    throw new Error("Format backup JSON tidak valid (harus berupa objek).");
  }

  const record = raw as Partial<NgkosDatabaseSnapshot>;
  const requiredArrays: (keyof Pick<
    NgkosDatabaseSnapshot,
    | "accounts"
    | "categories"
    | "transactions"
    | "budgets"
    | "recurring_bills"
    | "plan_groups"
    | "plans"
    | "plan_links"
  >)[] = [
    "accounts",
    "categories",
    "transactions",
    "budgets",
    "recurring_bills",
    "plan_groups",
    "plans",
    "plan_links",
  ];

  for (const key of requiredArrays) {
    if (!Array.isArray(record[key])) {
      throw new Error(`Format backup tidak lengkap: '${key}' harus berupa array.`);
    }
  }

  const accounts = clone(record.accounts!);
  const categories = clone(record.categories!);
  const transactions = clone(record.transactions!);
  const budgets = clone(record.budgets!);
  const recurring_bills = clone(record.recurring_bills!);
  const plan_groups = clone(record.plan_groups!);
  const plans = clone(record.plans!);
  const plan_links = clone(record.plan_links!);

  const providedCounters: Partial<DatabaseCounters> = record.counters ?? {};
  const counters: DatabaseCounters = {
    accounts: Math.max(
      providedCounters.accounts ?? 0,
      computeMaxId(accounts)
    ),
    categories: Math.max(
      providedCounters.categories ?? 0,
      computeMaxId(categories)
    ),
    transactions: Math.max(
      providedCounters.transactions ?? 0,
      computeMaxId(transactions)
    ),
    budgets: Math.max(providedCounters.budgets ?? 0, computeMaxId(budgets)),
    recurring_bills: Math.max(
      providedCounters.recurring_bills ?? 0,
      computeMaxId(recurring_bills)
    ),
    plan_groups: Math.max(
      providedCounters.plan_groups ?? 0,
      computeMaxId(plan_groups)
    ),
    plans: Math.max(providedCounters.plans ?? 0, computeMaxId(plans)),
    plan_links: Math.max(
      providedCounters.plan_links ?? 0,
      computeMaxId(plan_links)
    ),
  };

  return {
    version: SCHEMA_VERSION,
    exported_at:
      typeof record.exported_at === "string"
        ? record.exported_at
        : getNowTimestamp(),
    counters,
    accounts,
    categories,
    transactions,
    budgets,
    recurring_bills,
    plan_groups,
    plans,
    plan_links,
  };
}

/**
 * `localStorage`-backed implementation of `INgkosRepository` enforcing all
 * schema constraints, foreign key rules, and seed initialization.
 */
export class LocalStorageRepository implements INgkosRepository {
  private readonly storageKey: string;

  constructor(storageKey: string = STORAGE_KEY) {
    this.storageKey = storageKey;
  }

  private readDb(): NgkosDatabaseSnapshot {
    const raw = window.localStorage.getItem(this.storageKey);
    if (!raw) {
      const seed = buildSeedSnapshot();
      this.writeDb(seed);
      return seed;
    }

    try {
      const parsed = JSON.parse(raw) as unknown;
      return normalizeSnapshot(parsed);
    } catch {
      const seed = buildSeedSnapshot();
      this.writeDb(seed);
      return seed;
    }
  }

  private writeDb(db: NgkosDatabaseSnapshot): void {
    window.localStorage.setItem(this.storageKey, JSON.stringify(db));
  }

  private validateTransactionRecord(
    db: NgkosDatabaseSnapshot,
    candidate: Omit<Transaction, "id" | "created_at" | "updated_at">
  ): void {
    if (
      candidate.type !== "income" &&
      candidate.type !== "expense" &&
      candidate.type !== "transfer"
    ) {
      throw new Error("Tipe transaksi tidak valid.");
    }

    assertPositiveInt(candidate.amount, "Nominal transaksi");

    if (!candidate.note.trim()) {
      throw new Error("Catatan transaksi wajib diisi.");
    }

    if (!isValidIsoDate(candidate.transaction_date)) {
      throw new Error("Format tanggal transaksi harus YYYY-MM-DD yang valid.");
    }

    const sourceAcc = db.accounts.find((a) => a.id === candidate.account_id);
    if (!sourceAcc) {
      throw new Error("Akun sumber tidak ditemukan.");
    }

    if (candidate.type === "transfer") {
      if (candidate.to_account_id === null) {
        throw new Error("Akun tujuan wajib diisi untuk transaksi transfer.");
      }
      if (candidate.to_account_id === candidate.account_id) {
        throw new Error("Akun asal dan akun tujuan tidak boleh sama.");
      }
      const destAcc = db.accounts.find(
        (a) => a.id === candidate.to_account_id
      );
      if (!destAcc) {
        throw new Error("Akun tujuan tidak ditemukan.");
      }
      if (candidate.category_id !== null) {
        throw new Error("Transaksi transfer tidak boleh memiliki kategori.");
      }
      if (candidate.recurring_bill_id !== null) {
        throw new Error(
          "Transaksi transfer tidak boleh tertaut ke tagihan rutin."
        );
      }
    } else {
      if (candidate.to_account_id !== null) {
        throw new Error(
          "Akun tujuan hanya diperbolehkan untuk transaksi transfer."
        );
      }
      if (candidate.category_id === null) {
        throw new Error("Kategori wajib diisi.");
      }
      const cat = db.categories.find((c) => c.id === candidate.category_id);
      if (!cat) {
        throw new Error("Kategori tidak ditemukan.");
      }
      if (cat.type !== candidate.type) {
        throw new Error(
          `Kategori '${cat.name}' bertipe ${cat.type}, tidak cocok dengan transaksi ${candidate.type}.`
        );
      }
      if (candidate.recurring_bill_id !== null) {
        const bill = db.recurring_bills.find(
          (b) => b.id === candidate.recurring_bill_id
        );
        if (!bill) {
          throw new Error("Tagihan rutin tidak ditemukan.");
        }
      }
    }
  }

  private validatePlanRecord(
    db: NgkosDatabaseSnapshot,
    candidate: Omit<Plan, "id" | "created_at" | "updated_at">
  ): void {
    if (!candidate.name.trim()) {
      throw new Error("Nama rencana pembelian wajib diisi.");
    }

    assertPositiveInt(candidate.quantity, "Kuantitas");
    assertNonNegativeInt(candidate.min_budget, "Budget minimum");

    if (candidate.max_budget !== null) {
      assertNonNegativeInt(candidate.max_budget, "Budget maksimum");
      if (candidate.max_budget < candidate.min_budget) {
        throw new Error(
          "Budget maksimum tidak boleh lebih kecil dari budget minimum."
        );
      }
    }

    if (candidate.group_id !== null) {
      const grp = db.plan_groups.find((g) => g.id === candidate.group_id);
      if (!grp) {
        throw new Error("Grup rencana tidak ditemukan.");
      }
    }

    if (candidate.category_id !== null) {
      const cat = db.categories.find((c) => c.id === candidate.category_id);
      if (!cat) {
        throw new Error("Kategori tidak ditemukan.");
      }
    }

    if (candidate.account_id !== null) {
      const acc = db.accounts.find((a) => a.id === candidate.account_id);
      if (!acc) {
        throw new Error("Akun tidak ditemukan.");
      }
    }

    if (candidate.target_date !== null && !isValidIsoDate(candidate.target_date)) {
      throw new Error("Target tanggal harus berformat YYYY-MM-DD yang valid.");
    }

    if (candidate.status === "bought") {
      if (candidate.actual_price !== null) {
        assertPositiveInt(candidate.actual_price, "Harga aktual pembelian");
      }
      if (
        candidate.purchased_at !== null &&
        !isValidIsoDate(candidate.purchased_at)
      ) {
        throw new Error("Tanggal beli harus berformat YYYY-MM-DD yang valid.");
      }
      if (candidate.transaction_id !== null) {
        const tx = db.transactions.find(
          (t) => t.id === candidate.transaction_id
        );
        if (!tx) {
          throw new Error("Transaksi tertaut tidak ditemukan.");
        }
      }
    } else {
      if (
        candidate.actual_price !== null ||
        candidate.purchased_at !== null ||
        candidate.transaction_id !== null
      ) {
        throw new Error(
          "Plan yang belum dibeli tidak boleh menyimpan harga beli, tanggal beli, atau transaksi tertaut."
        );
      }
    }
  }

  private applyLinksForPlan(
    db: NgkosDatabaseSnapshot,
    planId: number,
    links: PlanLinkInput[]
  ): PlanLink[] {
    const now = getNowTimestamp();
    const cleanedLinks: PlanLink[] = [];
    let hasPrimary = false;

    for (const link of links) {
      const trimmedUrl = link.url.trim();
      if (!trimmedUrl) {
        throw new Error("URL link pembelian tidak boleh kosong.");
      }
      if (link.listed_price !== null) {
        assertPositiveInt(link.listed_price, "Harga di link toko");
      }
      const makePrimary = Boolean(link.is_primary) && !hasPrimary;
      if (makePrimary) {
        hasPrimary = true;
      }
      db.counters.plan_links += 1;
      cleanedLinks.push({
        id: db.counters.plan_links,
        plan_id: planId,
        title: link.title.trim(),
        url: trimmedUrl,
        listed_price: link.listed_price,
        is_primary: makePrimary,
        created_at: now,
      });
    }

    db.plan_links = db.plan_links
      .filter((item) => item.plan_id !== planId)
      .concat(cleanedLinks);

    return clone(cleanedLinks);
  }

  // -------------------------------------------------------------------------
  // Accounts
  // -------------------------------------------------------------------------

  async listAccounts(options?: { activeOnly?: boolean }): Promise<Account[]> {
    const db = this.readDb();
    const items = options?.activeOnly
      ? db.accounts.filter((a) => a.is_active)
      : db.accounts;
    return clone(items).sort((a, b) => a.id - b.id);
  }

  async getAccountById(id: number): Promise<Account | null> {
    const db = this.readDb();
    const found = db.accounts.find((a) => a.id === id);
    return found ? clone(found) : null;
  }

  async createAccount(input: CreateAccountInput): Promise<Account> {
    const db = this.readDb();
    const name = input.name.trim();
    if (!name) {
      throw new Error("Nama akun wajib diisi.");
    }
    if (!Number.isInteger(input.initial_balance)) {
      throw new Error("Saldo awal harus berupa bilangan bulat.");
    }
    const exists = db.accounts.some(
      (a) => a.name.toLowerCase() === name.toLowerCase()
    );
    if (exists) {
      throw new Error(`Akun '${name}' sudah ada.`);
    }

    db.counters.accounts += 1;
    const created: Account = {
      id: db.counters.accounts,
      name,
      type: input.type,
      initial_balance: input.initial_balance,
      is_active: input.is_active ?? true,
      created_at: getNowTimestamp(),
    };
    db.accounts.push(created);
    this.writeDb(db);
    return clone(created);
  }

  async updateAccount(id: number, input: UpdateAccountInput): Promise<Account> {
    const db = this.readDb();
    const target = db.accounts.find((a) => a.id === id);
    if (!target) {
      throw new Error("Akun tidak ditemukan.");
    }

    if (input.name !== undefined) {
      const name = input.name.trim();
      if (!name) {
        throw new Error("Nama akun tidak boleh kosong.");
      }
      const duplicate = db.accounts.some(
        (a) => a.id !== id && a.name.toLowerCase() === name.toLowerCase()
      );
      if (duplicate) {
        throw new Error(`Akun '${name}' sudah digunakan.`);
      }
      target.name = name;
    }
    if (input.type !== undefined) {
      target.type = input.type;
    }
    if (input.initial_balance !== undefined) {
      if (!Number.isInteger(input.initial_balance)) {
        throw new Error("Saldo awal harus berupa bilangan bulat.");
      }
      target.initial_balance = input.initial_balance;
    }
    if (input.is_active !== undefined) {
      target.is_active = input.is_active;
    }

    this.writeDb(db);
    return clone(target);
  }

  async deleteAccount(id: number): Promise<void> {
    const db = this.readDb();
    const exists = db.accounts.some((a) => a.id === id);
    if (!exists) {
      throw new Error("Akun tidak ditemukan.");
    }

    const usedInTx = db.transactions.some(
      (t) => t.account_id === id || t.to_account_id === id
    );
    if (usedInTx) {
      throw new Error(
        "Akun tidak dapat dihapus karena masih dipakai oleh transaksi. Nonaktifkan saja akun ini."
      );
    }

    db.recurring_bills = db.recurring_bills.map((b) =>
      b.default_account_id === id ? { ...b, default_account_id: null } : b
    );
    db.plans = db.plans.map((p) =>
      p.account_id === id ? { ...p, account_id: null } : p
    );
    db.accounts = db.accounts.filter((a) => a.id !== id);
    this.writeDb(db);
  }

  // -------------------------------------------------------------------------
  // Categories
  // -------------------------------------------------------------------------

  async listCategories(options?: {
    type?: CategoryType;
    activeOnly?: boolean;
  }): Promise<Category[]> {
    const db = this.readDb();
    return clone(
      db.categories.filter((c) => {
        if (options?.type && c.type !== options.type) return false;
        if (options?.activeOnly && !c.is_active) return false;
        return true;
      })
    ).sort((a, b) => a.id - b.id);
  }

  async getCategoryById(id: number): Promise<Category | null> {
    const db = this.readDb();
    const found = db.categories.find((c) => c.id === id);
    return found ? clone(found) : null;
  }

  async createCategory(input: CreateCategoryInput): Promise<Category> {
    const db = this.readDb();
    const name = input.name.trim();
    if (!name) {
      throw new Error("Nama kategori wajib diisi.");
    }
    const exists = db.categories.some(
      (c) =>
        c.type === input.type && c.name.toLowerCase() === name.toLowerCase()
    );
    if (exists) {
      throw new Error(`Kategori '${name}' (${input.type}) sudah ada.`);
    }

    db.counters.categories += 1;
    const created: Category = {
      id: db.counters.categories,
      name,
      type: input.type,
      is_active: input.is_active ?? true,
    };
    db.categories.push(created);
    this.writeDb(db);
    return clone(created);
  }

  async updateCategory(
    id: number,
    input: UpdateCategoryInput
  ): Promise<Category> {
    const db = this.readDb();
    const target = db.categories.find((c) => c.id === id);
    if (!target) {
      throw new Error("Kategori tidak ditemukan.");
    }

    const nextType = input.type ?? target.type;
    if (input.type !== undefined && input.type !== target.type) {
      const usedInTx = db.transactions.some((t) => t.category_id === id);
      const usedInBudgets = db.budgets.some((b) => b.category_id === id);
      const usedInBills = db.recurring_bills.some((b) => b.category_id === id);
      if (usedInTx || usedInBudgets || usedInBills) {
        throw new Error(
          "Tipe kategori tidak dapat diubah karena sudah terpakai pada transaksi, anggaran, atau tagihan."
        );
      }
    }

    const nextName =
      input.name !== undefined ? input.name.trim() : target.name;
    if (!nextName) {
      throw new Error("Nama kategori tidak boleh kosong.");
    }

    const duplicate = db.categories.some(
      (c) =>
        c.id !== id &&
        c.type === nextType &&
        c.name.toLowerCase() === nextName.toLowerCase()
    );
    if (duplicate) {
      throw new Error(`Kategori '${nextName}' (${nextType}) sudah ada.`);
    }

    target.name = nextName;
    target.type = nextType;
    if (input.is_active !== undefined) {
      target.is_active = input.is_active;
    }

    this.writeDb(db);
    return clone(target);
  }

  async deleteCategory(id: number): Promise<void> {
    const db = this.readDb();
    const exists = db.categories.some((c) => c.id === id);
    if (!exists) {
      throw new Error("Kategori tidak ditemukan.");
    }

    if (db.transactions.some((t) => t.category_id === id)) {
      throw new Error(
        "Kategori tidak dapat dihapus karena masih dipakai oleh transaksi. Nonaktifkan saja kategori ini."
      );
    }
    if (db.recurring_bills.some((b) => b.category_id === id)) {
      throw new Error(
        "Kategori tidak dapat dihapus karena masih dipakai oleh tagihan rutin."
      );
    }

    db.budgets = db.budgets.filter((b) => b.category_id !== id);
    db.plans = db.plans.map((p) =>
      p.category_id === id ? { ...p, category_id: null } : p
    );
    db.categories = db.categories.filter((c) => c.id !== id);
    this.writeDb(db);
  }

  // -------------------------------------------------------------------------
  // Transactions
  // -------------------------------------------------------------------------

  async listTransactions(filter?: TransactionFilter): Promise<Transaction[]> {
    const db = this.readDb();
    let rows = db.transactions.filter((tx) => {
      if (filter?.month && !tx.transaction_date.startsWith(`${filter.month}-`)) {
        return false;
      }
      if (filter?.date_from && tx.transaction_date < filter.date_from) {
        return false;
      }
      if (filter?.date_to && tx.transaction_date > filter.date_to) {
        return false;
      }
      if (filter?.type && tx.type !== filter.type) {
        return false;
      }
      if (
        filter?.account_id !== undefined &&
        filter.account_id !== null &&
        tx.account_id !== filter.account_id &&
        tx.to_account_id !== filter.account_id
      ) {
        return false;
      }
      if (
        filter?.category_id !== undefined &&
        filter.category_id !== null &&
        tx.category_id !== filter.category_id
      ) {
        return false;
      }
      if (filter?.search && filter.search.trim()) {
        const needle = filter.search.trim().toLowerCase();
        if (!tx.note.toLowerCase().includes(needle)) {
          return false;
        }
      }
      return true;
    });

    rows = rows.sort((a, b) => {
      if (a.transaction_date !== b.transaction_date) {
        return b.transaction_date.localeCompare(a.transaction_date);
      }
      return b.id - a.id;
    });

    if (filter?.limit && filter.limit > 0) {
      rows = rows.slice(0, filter.limit);
    }

    return clone(rows);
  }

  async getTransactionById(id: number): Promise<Transaction | null> {
    const db = this.readDb();
    const found = db.transactions.find((t) => t.id === id);
    return found ? clone(found) : null;
  }

  async createTransaction(input: CreateTransactionInput): Promise<Transaction> {
    const db = this.readDb();
    const candidate: Omit<Transaction, "id" | "created_at" | "updated_at"> = {
      type: input.type,
      amount: input.amount,
      account_id: input.account_id,
      to_account_id: input.type === "transfer" ? input.to_account_id : null,
      category_id: input.type === "transfer" ? null : input.category_id,
      recurring_bill_id:
        input.type === "transfer" ? null : (input.recurring_bill_id ?? null),
      note: input.note.trim(),
      transaction_date: input.transaction_date,
    };

    this.validateTransactionRecord(db, candidate);

    const now = getNowTimestamp();
    db.counters.transactions += 1;
    const created: Transaction = {
      id: db.counters.transactions,
      ...candidate,
      created_at: now,
      updated_at: now,
    };

    db.transactions.push(created);
    this.writeDb(db);
    return clone(created);
  }

  async updateTransaction(
    id: number,
    input: UpdateTransactionInput
  ): Promise<Transaction> {
    const db = this.readDb();
    const target = db.transactions.find((t) => t.id === id);
    if (!target) {
      throw new Error("Transaksi tidak ditemukan.");
    }

    const nextType = input.type ?? target.type;
    const candidate: Omit<Transaction, "id" | "created_at" | "updated_at"> = {
      type: nextType,
      amount: input.amount ?? target.amount,
      account_id: input.account_id ?? target.account_id,
      to_account_id:
        nextType === "transfer"
          ? input.to_account_id !== undefined
            ? input.to_account_id
            : target.to_account_id
          : null,
      category_id:
        nextType === "transfer"
          ? null
          : input.category_id !== undefined
            ? input.category_id
            : target.category_id,
      recurring_bill_id:
        nextType === "transfer"
          ? null
          : input.recurring_bill_id !== undefined
            ? input.recurring_bill_id
            : target.recurring_bill_id,
      note: input.note !== undefined ? input.note.trim() : target.note,
      transaction_date: input.transaction_date ?? target.transaction_date,
    };

    this.validateTransactionRecord(db, candidate);

    Object.assign(target, candidate, { updated_at: getNowTimestamp() });
    this.writeDb(db);
    return clone(target);
  }

  async deleteTransaction(id: number): Promise<void> {
    const db = this.readDb();
    const exists = db.transactions.some((t) => t.id === id);
    if (!exists) {
      throw new Error("Transaksi tidak ditemukan.");
    }

    db.plans = db.plans.map((p) =>
      p.transaction_id === id ? { ...p, transaction_id: null } : p
    );
    db.transactions = db.transactions.filter((t) => t.id !== id);
    this.writeDb(db);
  }

  // -------------------------------------------------------------------------
  // Budgets
  // -------------------------------------------------------------------------

  async listBudgets(month?: string): Promise<Budget[]> {
    const db = this.readDb();
    const items = month
      ? db.budgets.filter((b) => b.month === month)
      : db.budgets;
    return clone(items).sort((a, b) => a.id - b.id);
  }

  async upsertBudget(input: UpsertBudgetInput): Promise<Budget> {
    const db = this.readDb();
    const category = db.categories.find((c) => c.id === input.category_id);
    if (!category) {
      throw new Error("Kategori anggaran tidak ditemukan.");
    }
    if (category.type !== "expense") {
      throw new Error("Anggaran hanya dapat dibuat untuk kategori pengeluaran.");
    }
    if (!isValidMonthKey(input.month)) {
      throw new Error("Format bulan anggaran harus YYYY-MM.");
    }
    assertPositiveInt(input.limit_amount, "Batas anggaran");

    const existing = db.budgets.find(
      (b) => b.category_id === input.category_id && b.month === input.month
    );
    if (existing) {
      existing.limit_amount = input.limit_amount;
      this.writeDb(db);
      return clone(existing);
    }

    db.counters.budgets += 1;
    const created: Budget = {
      id: db.counters.budgets,
      category_id: input.category_id,
      month: input.month,
      limit_amount: input.limit_amount,
    };
    db.budgets.push(created);
    this.writeDb(db);
    return clone(created);
  }

  async deleteBudget(id: number): Promise<void> {
    const db = this.readDb();
    const exists = db.budgets.some((b) => b.id === id);
    if (!exists) {
      throw new Error("Anggaran tidak ditemukan.");
    }
    db.budgets = db.budgets.filter((b) => b.id !== id);
    this.writeDb(db);
  }

  // -------------------------------------------------------------------------
  // Recurring Bills
  // -------------------------------------------------------------------------

  async listRecurringBills(options?: {
    activeOnly?: boolean;
  }): Promise<RecurringBill[]> {
    const db = this.readDb();
    const items = options?.activeOnly
      ? db.recurring_bills.filter((b) => b.is_active)
      : db.recurring_bills;
    return clone(items).sort((a, b) => a.due_day - b.due_day || a.id - b.id);
  }

  async getRecurringBillById(id: number): Promise<RecurringBill | null> {
    const db = this.readDb();
    const found = db.recurring_bills.find((b) => b.id === id);
    return found ? clone(found) : null;
  }

  async createRecurringBill(
    input: CreateRecurringBillInput
  ): Promise<RecurringBill> {
    const db = this.readDb();
    const name = input.name.trim();
    if (!name) {
      throw new Error("Nama tagihan wajib diisi.");
    }
    const duplicate = db.recurring_bills.some(
      (b) => b.name.toLowerCase() === name.toLowerCase()
    );
    if (duplicate) {
      throw new Error(`Tagihan '${name}' sudah terdaftar.`);
    }

    assertPositiveInt(input.amount, "Nominal tagihan");
    if (
      !Number.isInteger(input.due_day) ||
      input.due_day < 1 ||
      input.due_day > 31
    ) {
      throw new Error("Tanggal jatuh tempo harus antara 1 sampai 31.");
    }

    const cat = db.categories.find((c) => c.id === input.category_id);
    if (!cat || cat.type !== "expense") {
      throw new Error("Tagihan rutin harus memakai kategori pengeluaran.");
    }

    if (input.default_account_id !== null) {
      const acc = db.accounts.find((a) => a.id === input.default_account_id);
      if (!acc) {
        throw new Error("Akun default tagihan tidak ditemukan.");
      }
    }

    db.counters.recurring_bills += 1;
    const created: RecurringBill = {
      id: db.counters.recurring_bills,
      name,
      amount: input.amount,
      category_id: input.category_id,
      default_account_id: input.default_account_id,
      due_day: input.due_day,
      is_active: input.is_active ?? true,
    };
    db.recurring_bills.push(created);
    this.writeDb(db);
    return clone(created);
  }

  async updateRecurringBill(
    id: number,
    input: UpdateRecurringBillInput
  ): Promise<RecurringBill> {
    const db = this.readDb();
    const target = db.recurring_bills.find((b) => b.id === id);
    if (!target) {
      throw new Error("Tagihan tidak ditemukan.");
    }

    if (input.name !== undefined) {
      const name = input.name.trim();
      if (!name) {
        throw new Error("Nama tagihan tidak boleh kosong.");
      }
      const duplicate = db.recurring_bills.some(
        (b) => b.id !== id && b.name.toLowerCase() === name.toLowerCase()
      );
      if (duplicate) {
        throw new Error(`Tagihan '${name}' sudah digunakan.`);
      }
      target.name = name;
    }

    if (input.amount !== undefined) {
      assertPositiveInt(input.amount, "Nominal tagihan");
      target.amount = input.amount;
    }

    if (input.due_day !== undefined) {
      if (
        !Number.isInteger(input.due_day) ||
        input.due_day < 1 ||
        input.due_day > 31
      ) {
        throw new Error("Tanggal jatuh tempo harus antara 1 sampai 31.");
      }
      target.due_day = input.due_day;
    }

    if (input.category_id !== undefined) {
      const cat = db.categories.find((c) => c.id === input.category_id);
      if (!cat || cat.type !== "expense") {
        throw new Error("Tagihan rutin harus memakai kategori pengeluaran.");
      }
      target.category_id = input.category_id;
    }

    if (input.default_account_id !== undefined) {
      if (input.default_account_id !== null) {
        const acc = db.accounts.find((a) => a.id === input.default_account_id);
        if (!acc) {
          throw new Error("Akun default tagihan tidak ditemukan.");
        }
      }
      target.default_account_id = input.default_account_id;
    }

    if (input.is_active !== undefined) {
      target.is_active = input.is_active;
    }

    this.writeDb(db);
    return clone(target);
  }

  async deleteRecurringBill(id: number): Promise<void> {
    const db = this.readDb();
    const exists = db.recurring_bills.some((b) => b.id === id);
    if (!exists) {
      throw new Error("Tagihan tidak ditemukan.");
    }

    db.transactions = db.transactions.map((t) =>
      t.recurring_bill_id === id ? { ...t, recurring_bill_id: null } : t
    );
    db.recurring_bills = db.recurring_bills.filter((b) => b.id !== id);
    this.writeDb(db);
  }

  // -------------------------------------------------------------------------
  // Plan Groups
  // -------------------------------------------------------------------------

  async listPlanGroups(options?: {
    includeArchived?: boolean;
  }): Promise<PlanGroup[]> {
    const db = this.readDb();
    const items = options?.includeArchived
      ? db.plan_groups
      : db.plan_groups.filter((g) => !g.is_archived);
    return clone(items).sort((a, b) => {
      if (a.is_archived !== b.is_archived) {
        return a.is_archived ? 1 : -1;
      }
      if (a.sort_order !== b.sort_order) {
        return a.sort_order - b.sort_order;
      }
      return a.name.localeCompare(b.name, "id");
    });
  }

  async getPlanGroupById(id: number): Promise<PlanGroup | null> {
    const db = this.readDb();
    const found = db.plan_groups.find((g) => g.id === id);
    return found ? clone(found) : null;
  }

  async createPlanGroup(input: CreatePlanGroupInput): Promise<PlanGroup> {
    const db = this.readDb();
    const name = input.name.trim();
    if (!name) {
      throw new Error("Nama grup rencana wajib diisi.");
    }
    const duplicate = db.plan_groups.some(
      (g) => g.name.toLowerCase() === name.toLowerCase()
    );
    if (duplicate) {
      throw new Error(`Grup rencana '${name}' sudah ada.`);
    }
    if (
      input.target_month !== undefined &&
      input.target_month !== null &&
      !isValidMonthKey(input.target_month)
    ) {
      throw new Error("Target bulan grup harus berformat YYYY-MM.");
    }

    const now = getNowTimestamp();
    db.counters.plan_groups += 1;
    const created: PlanGroup = {
      id: db.counters.plan_groups,
      name,
      description: (input.description ?? "").trim(),
      target_month: input.target_month ?? null,
      is_archived: input.is_archived ?? false,
      sort_order: input.sort_order ?? db.plan_groups.length,
      created_at: now,
      updated_at: now,
    };
    db.plan_groups.push(created);
    this.writeDb(db);
    return clone(created);
  }

  async updatePlanGroup(
    id: number,
    input: UpdatePlanGroupInput
  ): Promise<PlanGroup> {
    const db = this.readDb();
    const target = db.plan_groups.find((g) => g.id === id);
    if (!target) {
      throw new Error("Grup rencana tidak ditemukan.");
    }

    if (input.name !== undefined) {
      const name = input.name.trim();
      if (!name) {
        throw new Error("Nama grup rencana tidak boleh kosong.");
      }
      const duplicate = db.plan_groups.some(
        (g) => g.id !== id && g.name.toLowerCase() === name.toLowerCase()
      );
      if (duplicate) {
        throw new Error(`Grup rencana '${name}' sudah digunakan.`);
      }
      target.name = name;
    }

    if (input.description !== undefined) {
      target.description = input.description.trim();
    }

    if (input.target_month !== undefined) {
      if (
        input.target_month !== null &&
        !isValidMonthKey(input.target_month)
      ) {
        throw new Error("Target bulan grup harus berformat YYYY-MM.");
      }
      target.target_month = input.target_month;
    }

    if (input.is_archived !== undefined) {
      target.is_archived = input.is_archived;
    }

    if (input.sort_order !== undefined) {
      target.sort_order = input.sort_order;
    }

    target.updated_at = getNowTimestamp();
    this.writeDb(db);
    return clone(target);
  }

  async deletePlanGroup(id: number): Promise<void> {
    const db = this.readDb();
    const exists = db.plan_groups.some((g) => g.id === id);
    if (!exists) {
      throw new Error("Grup rencana tidak ditemukan.");
    }

    db.plans = db.plans.map((p) =>
      p.group_id === id ? { ...p, group_id: null } : p
    );
    db.plan_groups = db.plan_groups.filter((g) => g.id !== id);
    this.writeDb(db);
  }

  // -------------------------------------------------------------------------
  // Plans & Links
  // -------------------------------------------------------------------------

  async listPlans(): Promise<Plan[]> {
    const db = this.readDb();
    return clone(db.plans);
  }

  async getPlanById(id: number): Promise<Plan | null> {
    const db = this.readDb();
    const found = db.plans.find((p) => p.id === id);
    return found ? clone(found) : null;
  }

  async createPlan(input: CreatePlanInput): Promise<Plan> {
    const db = this.readDb();
    const candidate: Omit<Plan, "id" | "created_at" | "updated_at"> = {
      group_id: input.group_id,
      name: input.name.trim(),
      quantity: input.quantity,
      min_budget: input.min_budget,
      max_budget: input.max_budget,
      actual_price: null,
      status: "planned",
      priority: input.priority,
      category_id: input.category_id,
      account_id: input.account_id,
      transaction_id: null,
      target_date: input.target_date,
      purchased_at: null,
      note: (input.note ?? "").trim(),
    };

    this.validatePlanRecord(db, candidate);

    const now = getNowTimestamp();
    db.counters.plans += 1;
    const created: Plan = {
      id: db.counters.plans,
      ...candidate,
      created_at: now,
      updated_at: now,
    };

    db.plans.push(created);

    if (input.links && input.links.length > 0) {
      this.applyLinksForPlan(db, created.id, input.links);
    }

    this.writeDb(db);
    return clone(created);
  }

  async updatePlan(id: number, input: UpdatePlanInput): Promise<Plan> {
    const db = this.readDb();
    const target = db.plans.find((p) => p.id === id);
    if (!target) {
      throw new Error("Rencana pembelian tidak ditemukan.");
    }

    const nextStatus = input.status ?? target.status;
    const resetPurchaseFields = nextStatus !== "bought";

    const candidate: Omit<Plan, "id" | "created_at" | "updated_at"> = {
      group_id:
        input.group_id !== undefined ? input.group_id : target.group_id,
      name: input.name !== undefined ? input.name.trim() : target.name,
      quantity: input.quantity ?? target.quantity,
      min_budget: input.min_budget ?? target.min_budget,
      max_budget:
        input.max_budget !== undefined ? input.max_budget : target.max_budget,
      actual_price: resetPurchaseFields
        ? null
        : input.actual_price !== undefined
          ? input.actual_price
          : target.actual_price,
      status: nextStatus,
      priority: input.priority ?? target.priority,
      category_id:
        input.category_id !== undefined
          ? input.category_id
          : target.category_id,
      account_id:
        input.account_id !== undefined ? input.account_id : target.account_id,
      transaction_id: resetPurchaseFields
        ? null
        : input.transaction_id !== undefined
          ? input.transaction_id
          : target.transaction_id,
      target_date:
        input.target_date !== undefined
          ? input.target_date
          : target.target_date,
      purchased_at: resetPurchaseFields
        ? null
        : input.purchased_at !== undefined
          ? input.purchased_at
          : target.purchased_at,
      note: input.note !== undefined ? input.note.trim() : target.note,
    };

    this.validatePlanRecord(db, candidate);

    Object.assign(target, candidate, { updated_at: getNowTimestamp() });

    if (input.links !== undefined) {
      this.applyLinksForPlan(db, id, input.links);
    }

    this.writeDb(db);
    return clone(target);
  }

  async deletePlan(id: number): Promise<void> {
    const db = this.readDb();
    const exists = db.plans.some((p) => p.id === id);
    if (!exists) {
      throw new Error("Rencana pembelian tidak ditemukan.");
    }
    db.plan_links = db.plan_links.filter((l) => l.plan_id !== id);
    db.plans = db.plans.filter((p) => p.id !== id);
    this.writeDb(db);
  }

  async listPlanLinks(planId?: number): Promise<PlanLink[]> {
    const db = this.readDb();
    const items =
      planId !== undefined
        ? db.plan_links.filter((l) => l.plan_id === planId)
        : db.plan_links;
    return clone(items).sort((a, b) => {
      if (a.is_primary !== b.is_primary) {
        return a.is_primary ? -1 : 1;
      }
      return a.id - b.id;
    });
  }

  async replacePlanLinks(
    planId: number,
    links: PlanLinkInput[]
  ): Promise<PlanLink[]> {
    const db = this.readDb();
    const exists = db.plans.some((p) => p.id === planId);
    if (!exists) {
      throw new Error("Rencana pembelian tidak ditemukan.");
    }
    const saved = this.applyLinksForPlan(db, planId, links);
    this.writeDb(db);
    return saved;
  }

  // -------------------------------------------------------------------------
  // Snapshot / Backup / Seed
  // -------------------------------------------------------------------------

  async exportSnapshot(): Promise<NgkosDatabaseSnapshot> {
    const db = this.readDb();
    return clone({
      ...db,
      exported_at: getNowTimestamp(),
    });
  }

  async importSnapshot(raw: unknown): Promise<NgkosDatabaseSnapshot> {
    const snapshot = normalizeSnapshot(raw);

    // Ensure at least one default account / category exists if completely empty?
    // Respect exact imported contents as long as all relations are consistent.
    for (const tx of snapshot.transactions) {
      this.validateTransactionRecord(snapshot, tx);
    }
    for (const plan of snapshot.plans) {
      this.validatePlanRecord(snapshot, plan);
    }

    this.writeDb(snapshot);
    return clone(snapshot);
  }

  async resetToSeed(): Promise<NgkosDatabaseSnapshot> {
    const seed = buildSeedSnapshot();
    this.writeDb(seed);
    return clone(seed);
  }
}
