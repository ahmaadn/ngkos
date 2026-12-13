import { DEFAULT_FALLBACK_CATEGORY_NAME } from "../config/constants";
import type { INgkosRepository } from "../repositories/interface";
import { LocalStorageRepository } from "../repositories/localStorageRepo";
import type {
  Account,
  AccountBalance,
  BudgetStatus,
  Category,
  CategoryBreakdownItem,
  CategoryType,
  CreateAccountInput,
  CreateCategoryInput,
  CreatePlanGroupInput,
  CreatePlanInput,
  CreateRecurringBillInput,
  CreateTransactionInput,
  DashboardSummary,
  MarkPlanBoughtInput,
  MonthlySummaryView,
  NgkosDatabaseSnapshot,
  PayRecurringBillInput,
  PlanDetail,
  PlanFilter,
  PlanGroup,
  PlanGroupSummary,
  PlanLink,
  RecurringBill,
  RecurringBillStatus,
  Transaction,
  TransactionDetail,
  TransactionFilter,
  UpdateAccountInput,
  UpdateCategoryInput,
  UpdatePlanGroupInput,
  UpdatePlanInput,
  UpdateRecurringBillInput,
  UpdateTransactionInput,
  UpsertBudgetInput,
} from "../types/schema";
import {
  getDaysElapsedInMonth,
  getMonthStartDate,
  isValidIsoDate,
} from "../utils/date";

const PRIORITY_RANK: Record<"high" | "medium" | "low", number> = {
  high: 0,
  medium: 1,
  low: 2,
};

const STATUS_RANK: Record<"planned" | "bought" | "skipped", number> = {
  planned: 0,
  bought: 1,
  skipped: 2,
};

/**
 * Application service coordinating domain queries, computed views, and business rules.
 */
export class NgkosService {
  private repo: INgkosRepository;

  constructor(repo: INgkosRepository) {
    this.repo = repo;
  }

  switchBookStorage(storageKey: string): void {
    this.repo = new LocalStorageRepository(storageKey);
  }

  // -------------------------------------------------------------------------
  // Accounts & Balances (`v_account_balances`)
  // -------------------------------------------------------------------------

  async listAccounts(options?: { activeOnly?: boolean }): Promise<Account[]> {
    return this.repo.listAccounts(options);
  }

  async createAccount(input: CreateAccountInput): Promise<Account> {
    return this.repo.createAccount(input);
  }

  async updateAccount(
    id: number,
    input: UpdateAccountInput
  ): Promise<Account> {
    return this.repo.updateAccount(id, input);
  }

  async deleteAccount(id: number): Promise<void> {
    return this.repo.deleteAccount(id);
  }

  async getAccountBalances(options?: {
    includeInactive?: boolean;
  }): Promise<AccountBalance[]> {
    const [accounts, transactions] = await Promise.all([
      this.repo.listAccounts({ activeOnly: !options?.includeInactive }),
      this.repo.listTransactions(),
    ]);

    const deltaMap = new Map<number, number>();
    for (const tx of transactions) {
      if (tx.type === "income") {
        deltaMap.set(
          tx.account_id,
          (deltaMap.get(tx.account_id) ?? 0) + tx.amount
        );
      } else if (tx.type === "expense") {
        deltaMap.set(
          tx.account_id,
          (deltaMap.get(tx.account_id) ?? 0) - tx.amount
        );
      } else if (tx.type === "transfer") {
        deltaMap.set(
          tx.account_id,
          (deltaMap.get(tx.account_id) ?? 0) - tx.amount
        );
        if (tx.to_account_id !== null) {
          deltaMap.set(
            tx.to_account_id,
            (deltaMap.get(tx.to_account_id) ?? 0) + tx.amount
          );
        }
      }
    }

    return accounts.map((acc) => ({
      id: acc.id,
      name: acc.name,
      type: acc.type,
      initial_balance: acc.initial_balance,
      current_balance: acc.initial_balance + (deltaMap.get(acc.id) ?? 0),
      is_active: acc.is_active,
    }));
  }

  // -------------------------------------------------------------------------
  // Categories
  // -------------------------------------------------------------------------

  async listCategories(options?: {
    type?: CategoryType;
    activeOnly?: boolean;
  }): Promise<Category[]> {
    return this.repo.listCategories(options);
  }

  async createCategory(input: CreateCategoryInput): Promise<Category> {
    return this.repo.createCategory(input);
  }

  async updateCategory(
    id: number,
    input: UpdateCategoryInput
  ): Promise<Category> {
    return this.repo.updateCategory(id, input);
  }

  async deleteCategory(id: number): Promise<void> {
    return this.repo.deleteCategory(id);
  }

  // -------------------------------------------------------------------------
  // Transactions & Monthly Views (`v_monthly_summary`)
  // -------------------------------------------------------------------------

  async listTransactionDetails(
    filter: TransactionFilter = {}
  ): Promise<TransactionDetail[]> {
    const [transactions, accounts, categories, bills] = await Promise.all([
      this.repo.listTransactions({
        month: filter.month,
        date_from: filter.date_from,
        date_to: filter.date_to,
        type: filter.type,
        account_id: filter.account_id,
        category_id: filter.category_id,
      }),
      this.repo.listAccounts({ activeOnly: false }),
      this.repo.listCategories({ activeOnly: false }),
      this.repo.listRecurringBills({ activeOnly: false }),
    ]);

    const accountMap = new Map(accounts.map((a) => [a.id, a.name]));
    const categoryMap = new Map(categories.map((c) => [c.id, c.name]));
    const billMap = new Map(bills.map((b) => [b.id, b.name]));

    let details: TransactionDetail[] = transactions.map((tx) => ({
      ...tx,
      account_name: accountMap.get(tx.account_id) ?? `Akun #${tx.account_id}`,
      to_account_name:
        tx.to_account_id !== null
          ? (accountMap.get(tx.to_account_id) ?? `Akun #${tx.to_account_id}`)
          : null,
      category_name:
        tx.category_id !== null
          ? (categoryMap.get(tx.category_id) ?? `Kategori #${tx.category_id}`)
          : null,
      recurring_bill_name:
        tx.recurring_bill_id !== null
          ? (billMap.get(tx.recurring_bill_id) ?? null)
          : null,
    }));

    const searchNeedle = filter.search?.trim().toLowerCase();
    if (searchNeedle) {
      details = details.filter((item) => {
        const haystack = [
          item.note,
          item.account_name,
          item.to_account_name ?? "",
          item.category_name ?? "",
          item.recurring_bill_name ?? "",
        ]
          .join(" ")
          .toLowerCase();
        return haystack.includes(searchNeedle);
      });
    }

    if (filter.limit && filter.limit > 0) {
      details = details.slice(0, filter.limit);
    }

    return details;
  }

  async createTransaction(
    input: CreateTransactionInput
  ): Promise<Transaction> {
    return this.repo.createTransaction(input);
  }

  async updateTransaction(
    id: number,
    input: UpdateTransactionInput
  ): Promise<Transaction> {
    return this.repo.updateTransaction(id, input);
  }

  async deleteTransaction(id: number): Promise<void> {
    return this.repo.deleteTransaction(id);
  }

  async listMonthlySummaries(): Promise<MonthlySummaryView[]> {
    const transactions = await this.repo.listTransactions();
    const byMonth = new Map<
      string,
      { total_income: number; total_expense: number }
    >();

    for (const tx of transactions) {
      const month = tx.transaction_date.slice(0, 7);
      const entry = byMonth.get(month) ?? {
        total_income: 0,
        total_expense: 0,
      };
      if (tx.type === "income") entry.total_income += tx.amount;
      if (tx.type === "expense") entry.total_expense += tx.amount;
      byMonth.set(month, entry);
    }

    return Array.from(byMonth.entries())
      .sort(([a], [b]) => b.localeCompare(a))
      .map(([month, totals]) => ({
        month,
        total_income: totals.total_income,
        total_expense: totals.total_expense,
        net_cashflow: totals.total_income - totals.total_expense,
      }));
  }

  // -------------------------------------------------------------------------
  // Budgets (`v_budget_status`)
  // -------------------------------------------------------------------------

  async getBudgetStatuses(monthKey: string): Promise<BudgetStatus[]> {
    const [budgets, categories, monthTransactions] = await Promise.all([
      this.repo.listBudgets(monthKey),
      this.repo.listCategories({ activeOnly: false }),
      this.repo.listTransactions({ month: monthKey, type: "expense" }),
    ]);

    const categoryMap = new Map(categories.map((c) => [c.id, c.name]));
    const spentByCategory = new Map<number, number>();
    for (const tx of monthTransactions) {
      if (tx.category_id !== null) {
        spentByCategory.set(
          tx.category_id,
          (spentByCategory.get(tx.category_id) ?? 0) + tx.amount
        );
      }
    }

    return budgets
      .map((budget) => {
        const spent = spentByCategory.get(budget.category_id) ?? 0;
        const remaining = budget.limit_amount - spent;
        const usagePercent =
          Math.round(((spent * 100) / budget.limit_amount) * 10) / 10;
        return {
          budget_id: budget.id,
          month: budget.month,
          category_id: budget.category_id,
          category_name:
            categoryMap.get(budget.category_id) ??
            `Kategori #${budget.category_id}`,
          limit_amount: budget.limit_amount,
          spent_amount: spent,
          remaining_amount: remaining,
          usage_percent: usagePercent,
        };
      })
      .sort((a, b) => b.usage_percent - a.usage_percent);
  }

  async upsertBudget(input: UpsertBudgetInput): Promise<BudgetStatus> {
    const saved = await this.repo.upsertBudget(input);
    const statuses = await this.getBudgetStatuses(saved.month);
    const found = statuses.find((s) => s.budget_id === saved.id);
    if (!found) {
      throw new Error("Gagal memuat status anggaran terbaru.");
    }
    return found;
  }

  async deleteBudget(budgetId: number): Promise<void> {
    return this.repo.deleteBudget(budgetId);
  }

  // -------------------------------------------------------------------------
  // Recurring Bills
  // -------------------------------------------------------------------------

  async getRecurringBillStatuses(
    monthKey: string,
    options?: { activeOnly?: boolean }
  ): Promise<RecurringBillStatus[]> {
    const [bills, categories, accounts, monthTransactions] = await Promise.all([
      this.repo.listRecurringBills({ activeOnly: options?.activeOnly }),
      this.repo.listCategories({ activeOnly: false }),
      this.repo.listAccounts({ activeOnly: false }),
      this.repo.listTransactions({ month: monthKey }),
    ]);

    const categoryMap = new Map(categories.map((c) => [c.id, c.name]));
    const accountMap = new Map(accounts.map((a) => [a.id, a.name]));

    const paidMap = new Map<number, Transaction[]>();
    for (const tx of monthTransactions) {
      if (tx.recurring_bill_id !== null) {
        const list = paidMap.get(tx.recurring_bill_id) ?? [];
        list.push(tx);
        paidMap.set(tx.recurring_bill_id, list);
      }
    }

    return bills.map((bill) => {
      const payments = paidMap.get(bill.id) ?? [];
      const paidAmount = payments.reduce((sum, tx) => sum + tx.amount, 0);
      const latestPayment = payments[0] ?? null;
      return {
        bill,
        category_name:
          categoryMap.get(bill.category_id) ?? `Kategori #${bill.category_id}`,
        default_account_name:
          bill.default_account_id !== null
            ? (accountMap.get(bill.default_account_id) ?? null)
            : null,
        month: monthKey,
        is_paid: payments.length > 0,
        paid_amount: paidAmount,
        paid_date: latestPayment ? latestPayment.transaction_date : null,
        transaction_id: latestPayment ? latestPayment.id : null,
      };
    });
  }

  async createRecurringBill(
    input: CreateRecurringBillInput
  ): Promise<RecurringBill> {
    return this.repo.createRecurringBill(input);
  }

  async updateRecurringBill(
    id: number,
    input: UpdateRecurringBillInput
  ): Promise<RecurringBill> {
    return this.repo.updateRecurringBill(id, input);
  }

  async deleteRecurringBill(id: number): Promise<void> {
    return this.repo.deleteRecurringBill(id);
  }

  async payRecurringBill(input: PayRecurringBillInput): Promise<Transaction> {
    const bill = await this.repo.getRecurringBillById(input.bill_id);
    if (!bill) {
      throw new Error("Tagihan rutin tidak ditemukan.");
    }
    return this.repo.createTransaction({
      type: "expense",
      amount: input.amount,
      account_id: input.account_id,
      to_account_id: null,
      category_id: bill.category_id,
      recurring_bill_id: bill.id,
      note: input.note.trim() || `Bayar tagihan: ${bill.name}`,
      transaction_date: input.transaction_date,
    });
  }

  // -------------------------------------------------------------------------
  // Plan Groups, Plans, & Links (`v_plan_groups_summary`, `v_plans_detail`)
  // -------------------------------------------------------------------------

  async listPlanGroups(options?: {
    includeArchived?: boolean;
  }): Promise<PlanGroup[]> {
    return this.repo.listPlanGroups(options);
  }

  async createPlanGroup(input: CreatePlanGroupInput): Promise<PlanGroup> {
    return this.repo.createPlanGroup(input);
  }

  async updatePlanGroup(
    id: number,
    input: UpdatePlanGroupInput
  ): Promise<PlanGroup> {
    return this.repo.updatePlanGroup(id, input);
  }

  async deletePlanGroup(id: number): Promise<void> {
    return this.repo.deletePlanGroup(id);
  }

  async getPlanGroupSummaries(): Promise<PlanGroupSummary[]> {
    const [groups, plans] = await Promise.all([
      this.repo.listPlanGroups({ includeArchived: true }),
      this.repo.listPlans(),
    ]);

    return groups.map((group) => {
      const groupPlans = plans.filter((p) => p.group_id === group.id);
      let plannedCount = 0;
      let boughtCount = 0;
      let skippedCount = 0;
      let plannedMinTotal = 0;
      let plannedMaxTotal = 0;
      let actualSpentTotal = 0;

      for (const plan of groupPlans) {
        if (plan.status === "planned") {
          plannedCount += 1;
          plannedMinTotal += plan.min_budget;
          plannedMaxTotal += plan.max_budget ?? plan.min_budget;
        } else if (plan.status === "bought") {
          boughtCount += 1;
          actualSpentTotal += plan.actual_price ?? 0;
        } else if (plan.status === "skipped") {
          skippedCount += 1;
        }
      }

      return {
        group_id: group.id,
        group_name: group.name,
        description: group.description,
        target_month: group.target_month,
        is_archived: group.is_archived,
        sort_order: group.sort_order,
        total_items: groupPlans.length,
        planned_count: plannedCount,
        bought_count: boughtCount,
        skipped_count: skippedCount,
        planned_min_total: plannedMinTotal,
        planned_max_total: plannedMaxTotal,
        actual_spent_total: actualSpentTotal,
      };
    });
  }

  async listPlanDetails(filter: PlanFilter = {}): Promise<PlanDetail[]> {
    const [plans, groups, categories, accounts, allLinks] = await Promise.all([
      this.repo.listPlans(),
      this.repo.listPlanGroups({ includeArchived: true }),
      this.repo.listCategories({ activeOnly: false }),
      this.repo.listAccounts({ activeOnly: false }),
      this.repo.listPlanLinks(),
    ]);

    const groupMap = new Map(groups.map((g) => [g.id, g]));
    const categoryMap = new Map(categories.map((c) => [c.id, c.name]));
    const accountMap = new Map(accounts.map((a) => [a.id, a.name]));
    const linksByPlan = new Map<number, PlanLink[]>();

    for (const link of allLinks) {
      const list = linksByPlan.get(link.plan_id) ?? [];
      list.push(link);
      linksByPlan.set(link.plan_id, list);
    }

    const searchNeedle = filter.search?.trim().toLowerCase() ?? "";

    return plans
      .filter((plan) => {
        const group =
          plan.group_id !== null ? groupMap.get(plan.group_id) : null;
        if (
          !filter.include_archived_groups &&
          group?.is_archived &&
          filter.group_id !== group.id
        ) {
          return false;
        }
        if (filter.group_id === "ungrouped") {
          if (plan.group_id !== null) return false;
        } else if (
          typeof filter.group_id === "number" &&
          plan.group_id !== filter.group_id
        ) {
          return false;
        }
        if (filter.status && plan.status !== filter.status) {
          return false;
        }
        if (filter.priority && plan.priority !== filter.priority) {
          return false;
        }
        if (searchNeedle) {
          const catName =
            plan.category_id !== null
              ? (categoryMap.get(plan.category_id) ?? "")
              : "";
          const grpName = group?.name ?? "Tanpa Grup";
          const linkText = (linksByPlan.get(plan.id) ?? [])
            .map((l) => `${l.title} ${l.url}`)
            .join(" ");
          const haystack =
            `${plan.name} ${plan.note} ${catName} ${grpName} ${linkText}`.toLowerCase();
          if (!haystack.includes(searchNeedle)) return false;
        }
        return true;
      })
      .map((plan) => {
        const links = linksByPlan.get(plan.id) ?? [];
        const primary = links.find((l) => l.is_primary) ?? links[0] ?? null;
        return {
          ...plan,
          group_name:
            plan.group_id !== null
              ? (groupMap.get(plan.group_id)?.name ?? null)
              : null,
          category_name:
            plan.category_id !== null
              ? (categoryMap.get(plan.category_id) ?? null)
              : null,
          account_name:
            plan.account_id !== null
              ? (accountMap.get(plan.account_id) ?? null)
              : null,
          link_count: links.length,
          primary_link: primary ? primary.url : null,
          links,
        };
      })
      .sort((a, b) => {
        if (a.status !== b.status) {
          return STATUS_RANK[a.status] - STATUS_RANK[b.status];
        }
        if (a.priority !== b.priority) {
          return PRIORITY_RANK[a.priority] - PRIORITY_RANK[b.priority];
        }
        if (a.target_date !== b.target_date) {
          if (a.target_date === null) return 1;
          if (b.target_date === null) return -1;
          return a.target_date.localeCompare(b.target_date);
        }
        return b.id - a.id;
      });
  }

  async createPlan(input: CreatePlanInput): Promise<PlanDetail> {
    const created = await this.repo.createPlan(input);
    const list = await this.listPlanDetails({ include_archived_groups: true });
    const detail = list.find((item) => item.id === created.id);
    if (!detail) {
      throw new Error("Gagal memuat detail rencana pembelian.");
    }
    return detail;
  }

  async updatePlan(id: number, input: UpdatePlanInput): Promise<PlanDetail> {
    await this.repo.updatePlan(id, input);
    const list = await this.listPlanDetails({ include_archived_groups: true });
    const detail = list.find((item) => item.id === id);
    if (!detail) {
      throw new Error("Gagal memuat detail rencana pembelian.");
    }
    return detail;
  }

  async deletePlan(id: number): Promise<void> {
    return this.repo.deletePlan(id);
  }

  async markPlanBought(
    planId: number,
    input: MarkPlanBoughtInput
  ): Promise<PlanDetail> {
    const plan = await this.repo.getPlanById(planId);
    if (!plan) {
      throw new Error("Rencana pembelian tidak ditemukan.");
    }
    if (!Number.isInteger(input.actual_price) || input.actual_price <= 0) {
      throw new Error("Harga aktual pembelian harus lebih dari 0.");
    }
    if (!isValidIsoDate(input.purchased_at)) {
      throw new Error("Tanggal pembelian tidak valid.");
    }

    let linkedTransactionId: number | null = null;
    const chosenAccountId = input.account_id ?? plan.account_id;

    if (input.record_transaction) {
      if (chosenAccountId === null) {
        throw new Error(
          "Pilih akun sumber untuk mencatat transaksi pengeluaran."
        );
      }

      let resolvedCategoryId = input.category_id ?? plan.category_id;
      const expenseCategories = await this.repo.listCategories({
        type: "expense",
        activeOnly: false,
      });

      if (resolvedCategoryId !== null) {
        const matched = expenseCategories.find(
          (c) => c.id === resolvedCategoryId
        );
        if (!matched) {
          resolvedCategoryId = null;
        }
      }

      if (resolvedCategoryId === null) {
        const fallback =
          expenseCategories.find(
            (c) =>
              c.name.toLowerCase() ===
              DEFAULT_FALLBACK_CATEGORY_NAME.toLowerCase()
          ) ?? expenseCategories[0];
        if (!fallback) {
          throw new Error(
            "Belum ada kategori pengeluaran untuk mencatat transaksi."
          );
        }
        resolvedCategoryId = fallback.id;
      }

      const txNote = input.note?.trim() || `Beli: ${plan.name}`;
      const tx = await this.repo.createTransaction({
        type: "expense",
        amount: input.actual_price,
        account_id: chosenAccountId,
        to_account_id: null,
        category_id: resolvedCategoryId,
        recurring_bill_id: null,
        note: txNote,
        transaction_date: input.purchased_at,
      });
      linkedTransactionId = tx.id;
    }

    await this.repo.updatePlan(planId, {
      status: "bought",
      actual_price: input.actual_price,
      purchased_at: input.purchased_at,
      account_id: chosenAccountId,
      transaction_id: linkedTransactionId,
    });

    const list = await this.listPlanDetails({ include_archived_groups: true });
    const detail = list.find((item) => item.id === planId);
    if (!detail) {
      throw new Error("Gagal memuat detail rencana pembelian.");
    }
    return detail;
  }

  async markPlanSkipped(planId: number, reason?: string): Promise<PlanDetail> {
    const plan = await this.repo.getPlanById(planId);
    if (!plan) {
      throw new Error("Rencana pembelian tidak ditemukan.");
    }
    const trimmedReason = reason?.trim() ?? "";
    const nextNote = trimmedReason
      ? plan.note
        ? `${plan.note}\n[Batal beli: ${trimmedReason}]`
        : `[Batal beli: ${trimmedReason}]`
      : plan.note;

    return this.updatePlan(planId, {
      status: "skipped",
      actual_price: null,
      purchased_at: null,
      transaction_id: null,
      note: nextNote,
    });
  }

  async reopenPlan(planId: number): Promise<PlanDetail> {
    return this.updatePlan(planId, {
      status: "planned",
      actual_price: null,
      purchased_at: null,
      transaction_id: null,
    });
  }

  // -------------------------------------------------------------------------
  // Dashboard Aggregated Summary
  // -------------------------------------------------------------------------

  async getDashboardSummary(monthKey: string): Promise<DashboardSummary> {
    const [
      accountBalances,
      allTransactions,
      categories,
      budgetStatuses,
      dueBills,
      plans,
    ] = await Promise.all([
      this.getAccountBalances({ includeInactive: false }),
      this.repo.listTransactions(),
      this.repo.listCategories({ activeOnly: false }),
      this.getBudgetStatuses(monthKey),
      this.getRecurringBillStatuses(monthKey, { activeOnly: true }),
      this.repo.listPlans(),
    ]);

    const categoryMap = new Map(categories.map((c) => [c.id, c.name]));
    const monthStart = getMonthStartDate(monthKey);
    const activeAccountIds = new Set(accountBalances.map((a) => a.id));

    let openingBalance = accountBalances.reduce(
      (sum, acc) => sum + acc.initial_balance,
      0
    );
    let totalIncome = 0;
    let totalExpense = 0;
    const expenseTotals = new Map<
      number | null,
      { name: string; amount: number }
    >();

    for (const tx of allTransactions) {
      if (tx.transaction_date < monthStart) {
        if (tx.type === "income" && activeAccountIds.has(tx.account_id)) {
          openingBalance += tx.amount;
        } else if (
          tx.type === "expense" &&
          activeAccountIds.has(tx.account_id)
        ) {
          openingBalance -= tx.amount;
        } else if (tx.type === "transfer") {
          if (activeAccountIds.has(tx.account_id)) openingBalance -= tx.amount;
          if (
            tx.to_account_id !== null &&
            activeAccountIds.has(tx.to_account_id)
          ) {
            openingBalance += tx.amount;
          }
        }
        continue;
      }

      if (!tx.transaction_date.startsWith(`${monthKey}-`)) {
        continue;
      }

      if (tx.type === "income") {
        totalIncome += tx.amount;
      } else if (tx.type === "expense") {
        totalExpense += tx.amount;
        const catId = tx.category_id;
        const catName =
          catId !== null
            ? (categoryMap.get(catId) ?? DEFAULT_FALLBACK_CATEGORY_NAME)
            : DEFAULT_FALLBACK_CATEGORY_NAME;
        const current = expenseTotals.get(catId) ?? {
          name: catName,
          amount: 0,
        };
        current.amount += tx.amount;
        expenseTotals.set(catId, current);
      }
    }

    const totalActiveBalance = accountBalances.reduce(
      (sum, acc) => sum + acc.current_balance,
      0
    );
    const netCashflow = totalIncome - totalExpense;
    const elapsedDays = getDaysElapsedInMonth(monthKey);
    const dailyAverageExpense = Math.floor(totalExpense / elapsedDays);
    const estimatedDaysRemaining =
      dailyAverageExpense > 0 && totalActiveBalance > 0
        ? Math.floor(totalActiveBalance / dailyAverageExpense)
        : null;

    const expenseByCategory: CategoryBreakdownItem[] = Array.from(
      expenseTotals.entries()
    )
      .map(([categoryId, data]) => ({
        category_id: categoryId,
        category_name: data.name,
        amount: data.amount,
        percent:
          totalExpense > 0
            ? Math.round(((data.amount * 100) / totalExpense) * 10) / 10
            : 0,
      }))
      .sort((a, b) => b.amount - a.amount || a.category_name.localeCompare(b.category_name));

    let plannedCount = 0;
    let plannedMinTotal = 0;
    let plannedMaxTotal = 0;
    for (const plan of plans) {
      if (plan.status === "planned") {
        plannedCount += 1;
        plannedMinTotal += plan.min_budget;
        plannedMaxTotal += plan.max_budget ?? plan.min_budget;
      }
    }

    return {
      month: monthKey,
      total_active_balance: totalActiveBalance,
      opening_balance: openingBalance,
      total_income: totalIncome,
      total_expense: totalExpense,
      net_cashflow: netCashflow,
      daily_average_expense: dailyAverageExpense,
      estimated_days_remaining: estimatedDaysRemaining,
      account_balances: accountBalances,
      expense_by_category: expenseByCategory,
      budget_statuses: budgetStatuses,
      due_bills: dueBills,
      active_plans: {
        planned_count: plannedCount,
        planned_min_total: plannedMinTotal,
        planned_max_total: plannedMaxTotal,
      },
    };
  }

  // -------------------------------------------------------------------------
  // Export & Backup Helpers
  // -------------------------------------------------------------------------

  exportTransactionsCsv(rows: TransactionDetail[]): string {
    const headers = [
      "id",
      "transaction_date",
      "type",
      "account",
      "to_account",
      "category",
      "recurring_bill",
      "amount",
      "note",
      "created_at",
    ];
    const escapeCell = (val: string | number): string => {
      const text = String(val);
      if (
        text.includes(",") ||
        text.includes('"') ||
        text.includes("\n") ||
        text.includes("\r")
      ) {
        return `"${text.replace(/"/g, '""')}"`;
      }
      return text;
    };

    const lines = [headers.join(",")];
    for (const tx of rows) {
      lines.push(
        [
          tx.id,
          tx.transaction_date,
          tx.type,
          tx.account_name,
          tx.to_account_name ?? "",
          tx.category_name ?? "",
          tx.recurring_bill_name ?? "",
          tx.amount,
          tx.note,
          tx.created_at,
        ]
          .map(escapeCell)
          .join(",")
      );
    }
    return lines.join("\n") + "\n";
  }

  exportTransactionsJson(rows: TransactionDetail[]): string {
    const payload = rows.map((tx) => ({
      id: tx.id,
      transaction_date: tx.transaction_date,
      type: tx.type,
      account_id: tx.account_id,
      account: tx.account_name,
      to_account_id: tx.to_account_id,
      to_account: tx.to_account_name,
      category_id: tx.category_id,
      category: tx.category_name,
      recurring_bill_id: tx.recurring_bill_id,
      recurring_bill: tx.recurring_bill_name,
      amount: tx.amount,
      note: tx.note,
      created_at: tx.created_at,
      updated_at: tx.updated_at,
    }));
    return JSON.stringify(payload, null, 2) + "\n";
  }

  async exportSnapshot(): Promise<NgkosDatabaseSnapshot> {
    return this.repo.exportSnapshot();
  }

  async importSnapshot(raw: unknown): Promise<NgkosDatabaseSnapshot> {
    return this.repo.importSnapshot(raw);
  }

  async resetToSeed(): Promise<NgkosDatabaseSnapshot> {
    return this.repo.resetToSeed();
  }
}

export function downloadTextFile(
  filename: string,
  content: string,
  mimeType: string
): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}

/** Singleton service instance backed by `LocalStorageRepository`. */
export const ngkosService = new NgkosService(new LocalStorageRepository());
