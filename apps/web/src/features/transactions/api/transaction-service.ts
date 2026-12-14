import { getRepository } from "@/lib/storage/repository-provider";
import type {
  CreateTransactionInput,
  MonthlySummaryView,
  Transaction,
  TransactionDetail,
  TransactionFilter,
  UpdateTransactionInput,
} from "@/lib/types";

export const transactionService = {
  async listTransactionDetails(
    filter: TransactionFilter = {}
  ): Promise<TransactionDetail[]> {
    const repo = getRepository();
    const [transactions, accounts, categories, bills] = await Promise.all([
      repo.listTransactions({
        month: filter.month,
        date_from: filter.date_from,
        date_to: filter.date_to,
        type: filter.type,
        account_id: filter.account_id,
        category_id: filter.category_id,
      }),
      repo.listAccounts({ activeOnly: false }),
      repo.listCategories({ activeOnly: false }),
      repo.listRecurringBills({ activeOnly: false }),
    ]);

    const accountMap = new Map(accounts.map((a) => [a.id, a.name]));
    const categoryMap = new Map(categories.map((c) => [c.id, c.name]));
    const billMap = new Map(bills.map((b) => [b.id, b.name]));

    let details: TransactionDetail[] = transactions.map((tx) => ({
      ...tx,
      account_name: accountMap.get(tx.account_id) ?? `Akun #${tx.account_id}`,
      to_account_name:
        tx.to_account_id !== null
          ? (accountMap.get(tx.to_account_id) ?? `Akun #${tx.to_account_id}`)
          : null,
      category_name:
        tx.category_id !== null
          ? (categoryMap.get(tx.category_id) ?? `Kategori #${tx.category_id}`)
          : null,
      recurring_bill_name:
        tx.recurring_bill_id !== null
          ? (billMap.get(tx.recurring_bill_id) ?? null)
          : null,
    }));

    const searchNeedle = filter.search?.trim().toLowerCase();
    if (searchNeedle) {
      details = details.filter((item) => {
        const haystack = [
          item.note,
          item.account_name,
          item.to_account_name ?? "",
          item.category_name ?? "",
          item.recurring_bill_name ?? "",
        ]
          .join(" ")
          .toLowerCase();
        return haystack.includes(searchNeedle);
      });
    }

    if (filter.limit && filter.limit > 0) {
      details = details.slice(0, filter.limit);
    }

    return details;
  },

  async createTransaction(
    input: CreateTransactionInput
  ): Promise<Transaction> {
    return getRepository().createTransaction(input);
  },

  async updateTransaction(
    id: number,
    input: UpdateTransactionInput
  ): Promise<Transaction> {
    return getRepository().updateTransaction(id, input);
  },

  async deleteTransaction(id: number): Promise<void> {
    return getRepository().deleteTransaction(id);
  },

  async listMonthlySummaries(): Promise<MonthlySummaryView[]> {
    const transactions = await getRepository().listTransactions();
    const byMonth = new Map<
      string,
      { total_income: number; total_expense: number }
    >();

    for (const tx of transactions) {
      const month = tx.transaction_date.slice(0, 7);
      const entry = byMonth.get(month) ?? {
        total_income: 0,
        total_expense: 0,
      };
      if (tx.type === "income") entry.total_income += tx.amount;
      if (tx.type === "expense") entry.total_expense += tx.amount;
      byMonth.set(month, entry);
    }

    return Array.from(byMonth.entries())
      .sort(([a], [b]) => b.localeCompare(a))
      .map(([month, totals]) => ({
        month,
        total_income: totals.total_income,
        total_expense: totals.total_expense,
        net_cashflow: totals.total_income - totals.total_expense,
      }));
  },
};
