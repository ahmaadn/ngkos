import {
  AMOUNT_SUFFIXES,
  MONTH_NAMES_ID,
  SHORT_MONTH_NAMES_ID,
} from "@/lib/constants";

// ---------------------------------------------------------------------------
// Currency / Rupiah Formatting & Parsing
// ---------------------------------------------------------------------------

const AMOUNT_PATTERN = /^(\d+(?:[.,]\d+)*)\s*(rb|ribu|k|jt|juta)?$/i;
const INTEGER_FORMATTER = new Intl.NumberFormat("id-ID");

export interface FormatRupiahOptions {
  /** Prefix positive amounts with `+` and negative amounts with `-`. */
  signed?: boolean;
  /** Render abbreviated format such as `Rp 1,5 jt` for compact UI displays. */
  compact?: boolean;
}

/**
 * Format an integer Rupiah amount using Indonesian thousand separators (`Rp 15.000`).
 */
export function formatRupiah(
  amount: number,
  options: FormatRupiahOptions = {}
): string {
  const safeValue = Math.round(Number.isFinite(amount) ? amount : 0);
  const absValue = Math.abs(safeValue);
  const signPrefix =
    safeValue < 0 ? "-" : options.signed && safeValue > 0 ? "+" : "";

  if (options.compact && absValue >= 1_000_000) {
    const millions = absValue / 1_000_000;
    const formatted = millions
      .toFixed(millions % 1 === 0 ? 0 : 1)
      .replace(".", ",");
    return `${signPrefix}Rp ${formatted} jt`;
  }

  return `${signPrefix}Rp ${INTEGER_FORMATTER.format(absValue)}`;
}

export interface ParseAmountOptions {
  allowZero?: boolean;
  allowNegative?: boolean;
  fieldLabel?: string;
}

/**
 * Parse flexible Rupiah text into an integer amount.
 *
 * Accepted examples: `15000`, `15.000`, `Rp 15.000`, `25rb`, `25k`, `25ribu`, `1,5jt`, `2juta`.
 */
export function parseAmount(
  rawInput: string | number,
  options: ParseAmountOptions = {}
): number {
  const label = options.fieldLabel ?? "Nominal";
  let value: number;

  if (typeof rawInput === "number") {
    if (!Number.isFinite(rawInput) || !Number.isInteger(rawInput)) {
      throw new Error(`${label} harus berupa bilangan bulat yang valid.`);
    }
    value = rawInput;
  } else {
    let cleaned = rawInput.trim().toLowerCase();
    if (!cleaned) {
      throw new Error(`${label} wajib diisi.`);
    }

    let isNegative = false;
    if (cleaned.startsWith("-")) {
      isNegative = true;
      cleaned = cleaned.slice(1).trim();
    }
    if (cleaned.startsWith("rp")) {
      cleaned = cleaned.slice(2).trim();
    }
    if (cleaned.startsWith("-")) {
      isNegative = true;
      cleaned = cleaned.slice(1).trim();
    }

    const match = AMOUNT_PATTERN.exec(cleaned);
    if (!match) {
      throw new Error(
        `${label} '${rawInput}' tidak valid. Contoh: 25000, 25.000, 25rb, 1,5jt`
      );
    }

    const numPart = match[1];
    const suffix = match[2]?.toLowerCase();

    if (!suffix) {
      const digitsOnly = numPart.replace(/[.,]/g, "");
      if (!digitsOnly) {
        throw new Error(`${label} '${rawInput}' tidak valid.`);
      }
      value = Number.parseInt(digitsOnly, 10);
    } else {
      const multiplier = AMOUNT_SUFFIXES[suffix];
      const normalized = numPart.replace(",", ".");
      const dotCount = (normalized.match(/\./g) ?? []).length;
      if (dotCount > 1) {
        throw new Error(`${label} '${rawInput}' tidak valid.`);
      }
      const decimalVal = Number.parseFloat(normalized);
      if (!Number.isFinite(decimalVal)) {
        throw new Error(`${label} '${rawInput}' tidak valid.`);
      }
      value = Math.round(decimalVal * multiplier);
    }

    if (isNegative) {
      value = -value;
    }
  }

  if (!Number.isSafeInteger(value)) {
    throw new Error(`${label} terlalu besar.`);
  }
  if (value < 0 && !options.allowNegative) {
    throw new Error(`${label} tidak boleh negatif.`);
  }
  if (value === 0 && !options.allowZero) {
    throw new Error(`${label} harus lebih dari 0.`);
  }
  return value;
}

/**
 * Safely try parsing an amount string for live previews without throwing.
 */
export function tryParseAmount(
  rawInput: string,
  options: ParseAmountOptions = {}
): number | null {
  try {
    return parseAmount(rawInput, options);
  } catch {
    return null;
  }
}

// ---------------------------------------------------------------------------
// Date & Month Formatting & Helpers
// ---------------------------------------------------------------------------

const ISO_DATE_PATTERN = /^(\d{4})-(\d{2})-(\d{2})$/;
const MONTH_KEY_PATTERN = /^(\d{4})-(\d{2})$/;

function pad2(value: number): string {
  return String(value).padStart(2, "0");
}

/** Return today's date in local timezone as `YYYY-MM-DD`. */
export function getTodayIso(): string {
  const now = new Date();
  return `${now.getFullYear()}-${pad2(now.getMonth() + 1)}-${pad2(now.getDate())}`;
}

/** Return the current month in local timezone as `YYYY-MM`. */
export function getCurrentMonthKey(): string {
  const now = new Date();
  return `${now.getFullYear()}-${pad2(now.getMonth() + 1)}`;
}

/** Return local datetime string `YYYY-MM-DD HH:MM:SS` matching SQLite `datetime('now', 'localtime')`. */
export function getNowTimestamp(): string {
  const now = new Date();
  return (
    `${now.getFullYear()}-${pad2(now.getMonth() + 1)}-${pad2(now.getDate())} ` +
    `${pad2(now.getHours())}:${pad2(now.getMinutes())}:${pad2(now.getSeconds())}`
  );
}

/** Validate an exact calendar `YYYY-MM-DD` date string (rejects `2026-02-30`, etc.). */
export function isValidIsoDate(value: string): boolean {
  const match = ISO_DATE_PATTERN.exec(value);
  if (!match) return false;
  const year = Number.parseInt(match[1], 10);
  const month = Number.parseInt(match[2], 10);
  const day = Number.parseInt(match[3], 10);
  if (month < 1 || month > 12 || day < 1 || day > 31) return false;
  const date = new Date(year, month - 1, day);
  return (
    date.getFullYear() === year &&
    date.getMonth() === month - 1 &&
    date.getDate() === day
  );
}

/** Validate a `YYYY-MM` month key. */
export function isValidMonthKey(value: string): boolean {
  const match = MONTH_KEY_PATTERN.exec(value);
  if (!match) return false;
  const month = Number.parseInt(match[2], 10);
  return month >= 1 && month <= 12;
}

/** Shift a `YYYY-MM` month key by `delta` months (positive or negative). */
export function shiftMonthKey(monthKey: string, delta: number): string {
  const match = MONTH_KEY_PATTERN.exec(monthKey);
  if (!match) return getCurrentMonthKey();
  const year = Number.parseInt(match[1], 10);
  const month = Number.parseInt(match[2], 10);
  const totalMonths = year * 12 + (month - 1) + delta;
  const nextYear = Math.floor(totalMonths / 12);
  const nextMonth = ((totalMonths % 12) + 12) % 12;
  return `${nextYear}-${pad2(nextMonth + 1)}`;
}

/** Format `YYYY-MM` as Indonesian month title, e.g. `Desember 2026`. */
export function formatMonthLabel(monthKey: string): string {
  const match = MONTH_KEY_PATTERN.exec(monthKey);
  if (!match) return monthKey;
  const year = Number.parseInt(match[1], 10);
  const month = Number.parseInt(match[2], 10);
  const name = MONTH_NAMES_ID[month - 1];
  return name ? `${name} ${year}` : monthKey;
}

/** Format `YYYY-MM-DD` as Indonesian short date, e.g. `8 Des 2026`. */
export function formatDateId(isoDate: string): string {
  const match = ISO_DATE_PATTERN.exec(isoDate);
  if (!match) return isoDate;
  const year = Number.parseInt(match[1], 10);
  const month = Number.parseInt(match[2], 10);
  const day = Number.parseInt(match[3], 10);
  const monthName = SHORT_MONTH_NAMES_ID[month - 1];
  return monthName ? `${day} ${monthName} ${year}` : isoDate;
}

/** Alias Indonesian-named helper for `formatDateId`. */
export const formatTanggal = formatDateId;

/** Return total days in a `YYYY-MM` calendar month. */
export function getDaysInMonth(monthKey: string): number {
  const match = MONTH_KEY_PATTERN.exec(monthKey);
  if (!match) return 30;
  const year = Number.parseInt(match[1], 10);
  const month = Number.parseInt(match[2], 10);
  return new Date(year, month, 0).getDate();
}

/**
 * Return elapsed days in `monthKey` relative to `todayIso` (minimum 1).
 * Past months return total days in that month; future months return 1.
 */
export function getDaysElapsedInMonth(
  monthKey: string,
  todayIso: string = getTodayIso()
): number {
  const currentMonth = todayIso.slice(0, 7);
  if (monthKey === currentMonth) {
    const day = Number.parseInt(todayIso.slice(8, 10), 10);
    return Math.max(1, Number.isFinite(day) ? day : 1);
  }
  if (monthKey < currentMonth) {
    return getDaysInMonth(monthKey);
  }
  return 1;
}

/** Return the first day `YYYY-MM-01` of a `YYYY-MM` month. */
export function getMonthStartDate(monthKey: string): string {
  return `${monthKey}-01`;
}

/** Return the last day `YYYY-MM-DD` of a `YYYY-MM` month. */
export function getMonthEndDate(monthKey: string): string {
  return `${monthKey}-${pad2(getDaysInMonth(monthKey))}`;
}
