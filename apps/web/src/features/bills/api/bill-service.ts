import { fetchRecurringBillStatuses } from "@/lib/storage/aggregations";
import { getRepository } from "@/lib/storage/repository-provider";
import type {
  CreateRecurringBillInput,
  PayRecurringBillInput,
  RecurringBill,
  RecurringBillStatus,
  Transaction,
  UpdateRecurringBillInput,
} from "@/lib/types";

export const billService = {
  async getRecurringBillStatuses(
    monthKey: string,
    options?: { activeOnly?: boolean }
  ): Promise<RecurringBillStatus[]> {
    return fetchRecurringBillStatuses(monthKey, options);
  },

  async createRecurringBill(
    input: CreateRecurringBillInput
  ): Promise<RecurringBill> {
    return getRepository().createRecurringBill(input);
  },

  async updateRecurringBill(
    id: number,
    input: UpdateRecurringBillInput
  ): Promise<RecurringBill> {
    return getRepository().updateRecurringBill(id, input);
  },

  async deleteRecurringBill(id: number): Promise<void> {
    return getRepository().deleteRecurringBill(id);
  },

  async payRecurringBill(input: PayRecurringBillInput): Promise<Transaction> {
    const repo = getRepository();
    const bill = await repo.getRecurringBillById(input.bill_id);
    if (!bill) {
      throw new Error("Tagihan rutin tidak ditemukan.");
    }
    return repo.createTransaction({
      type: "expense",
      amount: input.amount,
      account_id: input.account_id,
      to_account_id: null,
      category_id: bill.category_id,
      recurring_bill_id: bill.id,
      note: input.note.trim() || `Bayar tagihan: ${bill.name}`,
      transaction_date: input.transaction_date,
    });
  },
};
