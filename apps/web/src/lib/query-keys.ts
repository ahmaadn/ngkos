import type {
  CategoryType,
  PlanFilter,
  TransactionFilter,
} from "@/lib/types";

export const queryKeys = {
  auth: {
    session: ["auth", "session"] as const,
    onboarding: ["auth", "onboarding"] as const,
  },
  books: {
    all: ["books"] as const,
  },
  bookScope: (bookId: string) => ["book", bookId] as const,
  accounts: {
    all: (bookId: string) => ["book", bookId, "accounts"] as const,
    list: (bookId: string, options?: { activeOnly?: boolean }) =>
      ["book", bookId, "accounts", "list", options ?? {}] as const,
    balances: (bookId: string, options?: { includeInactive?: boolean }) =>
      ["book", bookId, "accounts", "balances", options ?? {}] as const,
  },
  categories: {
    all: (bookId: string) => ["book", bookId, "categories"] as const,
    list: (
      bookId: string,
      options?: { type?: CategoryType; activeOnly?: boolean }
    ) => ["book", bookId, "categories", "list", options ?? {}] as const,
  },
  transactions: {
    all: (bookId: string) => ["book", bookId, "transactions"] as const,
    list: (bookId: string, filter?: TransactionFilter) =>
      ["book", bookId, "transactions", "list", filter ?? {}] as const,
    monthlySummaries: (bookId: string) =>
      ["book", bookId, "transactions", "monthlySummaries"] as const,
  },
  budgets: {
    all: (bookId: string) => ["book", bookId, "budgets"] as const,
    statuses: (bookId: string, monthKey: string) =>
      ["book", bookId, "budgets", "statuses", monthKey] as const,
  },
  bills: {
    all: (bookId: string) => ["book", bookId, "bills"] as const,
    statuses: (
      bookId: string,
      monthKey: string,
      options?: { activeOnly?: boolean }
    ) => ["book", bookId, "bills", "statuses", monthKey, options ?? {}] as const,
  },
  plans: {
    all: (bookId: string) => ["book", bookId, "plans"] as const,
    groups: (bookId: string, options?: { includeArchived?: boolean }) =>
      ["book", bookId, "plans", "groups", options ?? {}] as const,
    groupSummaries: (bookId: string) =>
      ["book", bookId, "plans", "groupSummaries"] as const,
    details: (bookId: string, filter?: PlanFilter) =>
      ["book", bookId, "plans", "details", filter ?? {}] as const,
  },
  savings: {
    all: (bookId: string) => ["book", bookId, "savings"] as const,
  },
  dashboard: {
    all: (bookId: string) => ["book", bookId, "dashboard"] as const,
    summary: (bookId: string, monthKey: string) =>
      ["book", bookId, "dashboard", "summary", monthKey] as const,
  },
  backup: {
    snapshot: (bookId: string) =>
      ["book", bookId, "backup", "snapshot"] as const,
  },
};
