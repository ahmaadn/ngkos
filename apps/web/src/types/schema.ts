/** Domain schema types and DTOs mirroring `src/ngkos_cli/schema.py`. */

export type AccountType = "cash" | "bank" | "ewallet";
export type CategoryType = "income" | "expense";
export type TransactionType = "income" | "expense" | "transfer";
export type PlanStatus = "planned" | "bought" | "skipped";
export type PlanPriority = "low" | "medium" | "high";
export type ThemeMode = "dark" | "light";
export type BookColor = "blue" | "emerald" | "violet" | "amber" | "rose";

/** Cashbook workspace entity for multi-book switching. */
export interface Book {
  id: string;
  name: string;
  slug: string;
  color: BookColor;
  storageKey: string;
  created_at: string;
}

export interface CreateBookInput {
  name: string;
  slug?: string;
  color?: BookColor;
}

export interface UpdateBookInput {
  name?: string;
  slug?: string;
  color?: BookColor;
}

/** Account table entity (`accounts`). */
export interface Account {
  id: number;
  name: string;
  type: AccountType;
  initial_balance: number;
  is_active: boolean;
  created_at: string;
}

/** Category table entity (`categories`). */
export interface Category {
  id: number;
  name: string;
  type: CategoryType;
  is_active: boolean;
}

/** Transaction table entity (`transactions`). */
export interface Transaction {
  id: number;
  type: TransactionType;
  amount: number;
  account_id: number;
  to_account_id: number | null;
  category_id: number | null;
  recurring_bill_id: number | null;
  note: string;
  transaction_date: string;
  created_at: string;
  updated_at: string;
}

/** Budget table entity (`budgets`). */
export interface Budget {
  id: number;
  category_id: number;
  month: string;
  limit_amount: number;
}

/** Recurring bill table entity (`recurring_bills`). */
export interface RecurringBill {
  id: number;
  name: string;
  amount: number;
  category_id: number;
  default_account_id: number | null;
  due_day: number;
  is_active: boolean;
}

/** Plan group table entity (`plan_groups`). */
export interface PlanGroup {
  id: number;
  name: string;
  description: string;
  target_month: string | null;
  is_archived: boolean;
  sort_order: number;
  created_at: string;
  updated_at: string;
}

/** Purchase plan table entity (`plans`). */
export interface Plan {
  id: number;
  group_id: number | null;
  name: string;
  quantity: number;
  min_budget: number;
  max_budget: number | null;
  actual_price: number | null;
  status: PlanStatus;
  priority: PlanPriority;
  category_id: number | null;
  account_id: number | null;
  transaction_id: number | null;
  target_date: string | null;
  purchased_at: string | null;
  note: string;
  created_at: string;
  updated_at: string;
}

/** Purchase plan link table entity (`plan_links`). */
export interface PlanLink {
  id: number;
  plan_id: number;
  title: string;
  url: string;
  listed_price: number | null;
  is_primary: boolean;
  created_at: string;
}

// ---------------------------------------------------------------------------
// Computed Views & Joined Read Models
// ---------------------------------------------------------------------------

/** Computed account balance view (`v_account_balances`). */
export interface AccountBalance {
  id: number;
  name: string;
  type: AccountType;
  initial_balance: number;
  current_balance: number;
  is_active: boolean;
}

/** Computed monthly summary view (`v_monthly_summary`). */
export interface MonthlySummaryView {
  month: string;
  total_income: number;
  total_expense: number;
  net_cashflow: number;
}

/** Computed budget status view (`v_budget_status`). */
export interface BudgetStatus {
  budget_id: number;
  month: string;
  category_id: number;
  category_name: string;
  limit_amount: number;
  spent_amount: number;
  remaining_amount: number;
  usage_percent: number;
}

/** Recurring bill joined with payment status for a target month (`YYYY-MM`). */
export interface RecurringBillStatus {
  bill: RecurringBill;
  category_name: string;
  default_account_name: string | null;
  month: string;
  is_paid: boolean;
  paid_amount: number;
  paid_date: string | null;
  transaction_id: number | null;
}

/** Enriched transaction row with resolved relation names. */
export interface TransactionDetail extends Transaction {
  account_name: string;
  to_account_name: string | null;
  category_name: string | null;
  recurring_bill_name: string | null;
}

/** Computed plan group summary view (`v_plan_groups_summary`). */
export interface PlanGroupSummary {
  group_id: number;
  group_name: string;
  description: string;
  target_month: string | null;
  is_archived: boolean;
  sort_order: number;
  total_items: number;
  planned_count: number;
  bought_count: number;
  skipped_count: number;
  planned_min_total: number;
  planned_max_total: number;
  actual_spent_total: number;
}

/** Computed plan detail view (`v_plans_detail`) plus attached links. */
export interface PlanDetail extends Plan {
  group_name: string | null;
  category_name: string | null;
  account_name: string | null;
  link_count: number;
  primary_link: string | null;
  links: PlanLink[];
}

export interface CategoryBreakdownItem {
  category_id: number | null;
  category_name: string;
  amount: number;
  percent: number;
}

export interface ActivePlansOverview {
  planned_count: number;
  planned_min_total: number;
  planned_max_total: number;
}

/** Aggregated dashboard report for a selected active month (`YYYY-MM`). */
export interface DashboardSummary {
  month: string;
  total_active_balance: number;
  opening_balance: number;
  total_income: number;
  total_expense: number;
  net_cashflow: number;
  daily_average_expense: number;
  estimated_days_remaining: number | null;
  account_balances: AccountBalance[];
  expense_by_category: CategoryBreakdownItem[];
  budget_statuses: BudgetStatus[];
  due_bills: RecurringBillStatus[];
  active_plans: ActivePlansOverview;
}

// ---------------------------------------------------------------------------
// Input DTOs & Query Filters
// ---------------------------------------------------------------------------

export interface CreateAccountInput {
  name: string;
  type: AccountType;
  initial_balance: number;
  is_active?: boolean;
}

export interface UpdateAccountInput {
  name?: string;
  type?: AccountType;
  initial_balance?: number;
  is_active?: boolean;
}

export interface CreateCategoryInput {
  name: string;
  type: CategoryType;
  is_active?: boolean;
}

export interface UpdateCategoryInput {
  name?: string;
  type?: CategoryType;
  is_active?: boolean;
}

export interface CreateTransactionInput {
  type: TransactionType;
  amount: number;
  account_id: number;
  to_account_id: number | null;
  category_id: number | null;
  recurring_bill_id?: number | null;
  note: string;
  transaction_date: string;
}

export interface UpdateTransactionInput {
  type?: TransactionType;
  amount?: number;
  account_id?: number;
  to_account_id?: number | null;
  category_id?: number | null;
  recurring_bill_id?: number | null;
  note?: string;
  transaction_date?: string;
}

export interface TransactionFilter {
  month?: string | null;
  date_from?: string | null;
  date_to?: string | null;
  search?: string | null;
  type?: TransactionType | null;
  account_id?: number | null;
  category_id?: number | null;
  limit?: number | null;
}

export interface UpsertBudgetInput {
  category_id: number;
  month: string;
  limit_amount: number;
}

export interface CreateRecurringBillInput {
  name: string;
  amount: number;
  category_id: number;
  default_account_id: number | null;
  due_day: number;
  is_active?: boolean;
}

export interface UpdateRecurringBillInput {
  name?: string;
  amount?: number;
  category_id?: number;
  default_account_id?: number | null;
  due_day?: number;
  is_active?: boolean;
}

export interface PayRecurringBillInput {
  bill_id: number;
  amount: number;
  account_id: number;
  transaction_date: string;
  note: string;
}

export interface CreatePlanGroupInput {
  name: string;
  description?: string;
  target_month?: string | null;
  is_archived?: boolean;
  sort_order?: number;
}

export interface UpdatePlanGroupInput {
  name?: string;
  description?: string;
  target_month?: string | null;
  is_archived?: boolean;
  sort_order?: number;
}

export interface PlanLinkInput {
  title: string;
  url: string;
  listed_price: number | null;
  is_primary: boolean;
}

export interface CreatePlanInput {
  group_id: number | null;
  name: string;
  quantity: number;
  min_budget: number;
  max_budget: number | null;
  priority: PlanPriority;
  category_id: number | null;
  account_id: number | null;
  target_date: string | null;
  note?: string;
  links?: PlanLinkInput[];
}

export interface UpdatePlanInput {
  group_id?: number | null;
  name?: string;
  quantity?: number;
  min_budget?: number;
  max_budget?: number | null;
  actual_price?: number | null;
  status?: PlanStatus;
  priority?: PlanPriority;
  category_id?: number | null;
  account_id?: number | null;
  transaction_id?: number | null;
  target_date?: string | null;
  purchased_at?: string | null;
  note?: string;
  links?: PlanLinkInput[];
}

export interface MarkPlanBoughtInput {
  actual_price: number;
  purchased_at: string;
  account_id: number | null;
  record_transaction: boolean;
  category_id?: number | null;
  note?: string;
}

export interface PlanFilter {
  group_id?: number | "ungrouped" | null;
  status?: PlanStatus | null;
  priority?: PlanPriority | null;
  search?: string | null;
  include_archived_groups?: boolean;
}

// ---------------------------------------------------------------------------
// Backup & LocalStorage Persistence Envelope
// ---------------------------------------------------------------------------

export interface DatabaseCounters {
  accounts: number;
  categories: number;
  transactions: number;
  budgets: number;
  recurring_bills: number;
  plan_groups: number;
  plans: number;
  plan_links: number;
}

export interface NgkosDatabaseSnapshot {
  version: number;
  exported_at: string;
  counters: DatabaseCounters;
  accounts: Account[];
  categories: Category[];
  transactions: Transaction[];
  budgets: Budget[];
  recurring_bills: RecurringBill[];
  plan_groups: PlanGroup[];
  plans: Plan[];
  plan_links: PlanLink[];
}
