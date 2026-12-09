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
} from "../types/schema";

/**
 * Asynchronous repository contract for ngkos persistence.
 *
 * UI and service layers depend solely on this interface so the backing store
 * can switch seamlessly from `LocalStorageRepository` to a REST/SQLite API client.
 */
export interface INgkosRepository {
  // Accounts
  listAccounts(options?: { activeOnly?: boolean }): Promise<Account[]>;
  getAccountById(id: number): Promise<Account | null>;
  createAccount(input: CreateAccountInput): Promise<Account>;
  updateAccount(id: number, input: UpdateAccountInput): Promise<Account>;
  deleteAccount(id: number): Promise<void>;

  // Categories
  listCategories(options?: {
    type?: CategoryType;
    activeOnly?: boolean;
  }): Promise<Category[]>;
  getCategoryById(id: number): Promise<Category | null>;
  createCategory(input: CreateCategoryInput): Promise<Category>;
  updateCategory(id: number, input: UpdateCategoryInput): Promise<Category>;
  deleteCategory(id: number): Promise<void>;

  // Transactions
  listTransactions(filter?: TransactionFilter): Promise<Transaction[]>;
  getTransactionById(id: number): Promise<Transaction | null>;
  createTransaction(input: CreateTransactionInput): Promise<Transaction>;
  updateTransaction(
    id: number,
    input: UpdateTransactionInput
  ): Promise<Transaction>;
  deleteTransaction(id: number): Promise<void>;

  // Budgets
  listBudgets(month?: string): Promise<Budget[]>;
  upsertBudget(input: UpsertBudgetInput): Promise<Budget>;
  deleteBudget(id: number): Promise<void>;

  // Recurring Bills
  listRecurringBills(options?: {
    activeOnly?: boolean;
  }): Promise<RecurringBill[]>;
  getRecurringBillById(id: number): Promise<RecurringBill | null>;
  createRecurringBill(input: CreateRecurringBillInput): Promise<RecurringBill>;
  updateRecurringBill(
    id: number,
    input: UpdateRecurringBillInput
  ): Promise<RecurringBill>;
  deleteRecurringBill(id: number): Promise<void>;

  // Plan Groups
  listPlanGroups(options?: {
    includeArchived?: boolean;
  }): Promise<PlanGroup[]>;
  getPlanGroupById(id: number): Promise<PlanGroup | null>;
  createPlanGroup(input: CreatePlanGroupInput): Promise<PlanGroup>;
  updatePlanGroup(id: number, input: UpdatePlanGroupInput): Promise<PlanGroup>;
  deletePlanGroup(id: number): Promise<void>;

  // Plans & Links
  listPlans(): Promise<Plan[]>;
  getPlanById(id: number): Promise<Plan | null>;
  createPlan(input: CreatePlanInput): Promise<Plan>;
  updatePlan(id: number, input: UpdatePlanInput): Promise<Plan>;
  deletePlan(id: number): Promise<void>;
  listPlanLinks(planId?: number): Promise<PlanLink[]>;
  replacePlanLinks(
    planId: number,
    links: PlanLinkInput[]
  ): Promise<PlanLink[]>;

  // Snapshot / Backup / Reset
  exportSnapshot(): Promise<NgkosDatabaseSnapshot>;
  importSnapshot(snapshot: unknown): Promise<NgkosDatabaseSnapshot>;
  resetToSeed(): Promise<NgkosDatabaseSnapshot>;
}
