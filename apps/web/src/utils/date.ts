import { MONTH_NAMES_ID, SHORT_MONTH_NAMES_ID } from "../config/constants";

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
