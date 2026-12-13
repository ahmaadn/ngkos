import { describe, expect, it } from "vitest";
import { formatRupiah, formatTanggal, parseAmount } from "@/lib/format";

describe("format utilities", () => {
  it("formats Rupiah amounts in Indonesian locale", () => {
    expect(formatRupiah(15000)).toBe("Rp 15.000");
    expect(formatRupiah(-5000)).toBe("-Rp 5.000");
    expect(formatRupiah(1_500_000, { compact: true })).toBe("Rp 1,5 jt");
  });

  it("parses shorthand Rupiah suffixes", () => {
    expect(parseAmount("25rb")).toBe(25000);
    expect(parseAmount("1,5jt")).toBe(1500000);
  });

  it("formats ISO dates in Indonesian", () => {
    expect(formatTanggal("2026-12-08")).toBe("8 Des 2026");
  });
});
