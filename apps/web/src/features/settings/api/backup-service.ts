import { getRepository } from "@/lib/storage/repository-provider";
import type { NgkosDatabaseSnapshot, TransactionDetail } from "@/lib/types";

export const backupService = {
  exportTransactionsCsv(rows: TransactionDetail[]): string {
    const headers = [
      "id",
      "transaction_date",
      "type",
      "account",
      "to_account",
      "category",
      "recurring_bill",
      "amount",
      "note",
      "created_at",
    ];
    const escapeCell = (val: string | number): string => {
      const text = String(val);
      if (
        text.includes(",") ||
        text.includes('"') ||
        text.includes("\n") ||
        text.includes("\r")
      ) {
        return `"${text.replace(/"/g, '""')}"`;
      }
      return text;
    };

    const lines = [headers.join(",")];
    for (const tx of rows) {
      lines.push(
        [
          tx.id,
          tx.transaction_date,
          tx.type,
          tx.account_name,
          tx.to_account_name ?? "",
          tx.category_name ?? "",
          tx.recurring_bill_name ?? "",
          tx.amount,
          tx.note,
          tx.created_at,
        ]
          .map(escapeCell)
          .join(",")
      );
    }
    return lines.join("\n") + "\n";
  },

  exportTransactionsJson(rows: TransactionDetail[]): string {
    const payload = rows.map((tx) => ({
      id: tx.id,
      transaction_date: tx.transaction_date,
      type: tx.type,
      account_id: tx.account_id,
      account: tx.account_name,
      to_account_id: tx.to_account_id,
      to_account: tx.to_account_name,
      category_id: tx.category_id,
      category: tx.category_name,
      recurring_bill_id: tx.recurring_bill_id,
      recurring_bill: tx.recurring_bill_name,
      amount: tx.amount,
      note: tx.note,
      created_at: tx.created_at,
      updated_at: tx.updated_at,
    }));
    return JSON.stringify(payload, null, 2) + "\n";
  },

  async exportSnapshot(): Promise<NgkosDatabaseSnapshot> {
    return getRepository().exportSnapshot();
  },

  async importSnapshot(raw: unknown): Promise<NgkosDatabaseSnapshot> {
    return getRepository().importSnapshot(raw);
  },

  async resetToSeed(): Promise<NgkosDatabaseSnapshot> {
    return getRepository().resetToSeed();
  },
};
