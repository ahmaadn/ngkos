import { describe, expect, it } from "vitest";
import { transactionSchema } from "@/features/transactions/schemas";

describe("transactionSchema", () => {
  it("accepts a valid expense transaction", () => {
    const result = transactionSchema.safeParse({
      type: "expense",
      amount: 25000,
      account_id: 1,
      to_account_id: null,
      category_id: 2,
      transaction_date: "2026-12-13",
      note: "Makan siang",
    });

    expect(result.success).toBe(true);
  });

  it("rejects transfer to the same account", () => {
    const result = transactionSchema.safeParse({
      type: "transfer",
      amount: 50000,
      account_id: 1,
      to_account_id: 1,
      category_id: null,
      transaction_date: "2026-12-13",
      note: "",
    });

    expect(result.success).toBe(false);
  });

  it("rejects expense without category", () => {
    const result = transactionSchema.safeParse({
      type: "expense",
      amount: 10000,
      account_id: 1,
      to_account_id: null,
      category_id: null,
      transaction_date: "2026-12-13",
      note: "",
    });

    expect(result.success).toBe(false);
  });
});
