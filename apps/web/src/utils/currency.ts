import { AMOUNT_SUFFIXES } from "../config/constants";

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
