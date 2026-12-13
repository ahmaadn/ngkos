import type { AccountType, BookColor, CategoryType } from "../types/schema";

export const STORAGE_KEY = "ngkos.web.db.v2";
export const BOOKS_STORAGE_KEY = "ngkos.web.books";
export const ACTIVE_BOOK_STORAGE_KEY = "ngkos.web.active_book";
export const THEME_STORAGE_KEY = "ngkos.web.theme";
export const SCHEMA_VERSION = 2;

export const BOOK_COLOR_STYLES: Record<
  BookColor,
  { label: string; badgeClass: string }
> = {
  blue: { label: "Biru", badgeClass: "bg-blue-600 text-white" },
  emerald: { label: "Hijau", badgeClass: "bg-emerald-600 text-white" },
  violet: { label: "Ungu", badgeClass: "bg-violet-600 text-white" },
  amber: { label: "Kuning", badgeClass: "bg-amber-500 text-white" },
  rose: { label: "Merah", badgeClass: "bg-rose-600 text-white" },
};

export const DEFAULT_ACCOUNT_NAME = "Tunai";
export const DEFAULT_PLAN_GROUP_NAME = "Umum";
export const DEFAULT_FALLBACK_CATEGORY_NAME = "Lain-lain";

export const BUDGET_WARNING_PERCENT = 80;
export const BUDGET_DANGER_PERCENT = 100;

export const MONTH_NAMES_ID = [
  "Januari",
  "Februari",
  "Maret",
  "April",
  "Mei",
  "Juni",
  "Juli",
  "Agustus",
  "September",
  "Oktober",
  "November",
  "Desember",
] as const;

export const SHORT_MONTH_NAMES_ID = [
  "Jan",
  "Feb",
  "Mar",
  "Apr",
  "Mei",
  "Jun",
  "Jul",
  "Agu",
  "Sep",
  "Okt",
  "Nov",
  "Des",
] as const;

export const ACCOUNT_TYPE_LABELS: Record<AccountType, string> = {
  cash: "Tunai",
  bank: "Rekening Bank",
  ewallet: "E-Wallet",
};

export const CATEGORY_TYPE_LABELS: Record<CategoryType, string> = {
  expense: "Pengeluaran",
  income: "Pemasukan",
};

export const AMOUNT_SUFFIXES: Record<string, number> = {
  rb: 1_000,
  ribu: 1_000,
  k: 1_000,
  jt: 1_000_000,
  juta: 1_000_000,
};

export interface SeedAccountDef {
  name: string;
  type: AccountType;
  initial_balance: number;
}

export const SEED_ACCOUNTS: readonly SeedAccountDef[] = [
  { name: "Tunai", type: "cash", initial_balance: 0 },
  { name: "Rekening Utama", type: "bank", initial_balance: 0 },
  { name: "E-Wallet", type: "ewallet", initial_balance: 0 },
];

export interface SeedCategoryDef {
  name: string;
  type: CategoryType;
}

export const SEED_CATEGORIES: readonly SeedCategoryDef[] = [
  { name: "Bayar Kos", type: "expense" },
  { name: "Makan & Minum", type: "expense" },
  { name: "Listrik & Air", type: "expense" },
  { name: "Internet & Pulsa", type: "expense" },
  { name: "Laundry", type: "expense" },
  { name: "Transportasi", type: "expense" },
  { name: "Kebutuhan Harian", type: "expense" },
  { name: "Jajan & Nongkrong", type: "expense" },
  { name: "Lain-lain", type: "expense" },
  { name: "Kiriman Orang Tua", type: "income" },
  { name: "Gaji / Freelance", type: "income" },
  { name: "Beasiswa", type: "income" },
  { name: "Lain-lain", type: "income" },
];

export interface SeedPlanGroupDef {
  name: string;
  description: string;
  target_month: string | null;
  is_archived: boolean;
  sort_order: number;
}

export const SEED_PLAN_GROUPS: readonly SeedPlanGroupDef[] = [
  {
    name: "Umum",
    description: "Rencana pembelian umum",
    target_month: null,
    is_archived: false,
    sort_order: 0,
  },
];
