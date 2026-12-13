import { getRepository } from "@/lib/storage/repository-provider";
import type {
  BudgetStatus,
  RecurringBillStatus,
  Transaction,
} from "@/lib/types";

export async function fetchBudgetStatuses(
  monthKey: string
): Promise<BudgetStatus[]> {
  const repo = getRepository();
  const [budgets, categories, monthTransactions] = await Promise.all([
    repo.listBudgets(monthKey),
    repo.listCategories({ activeOnly: false }),
    repo.listTransactions({ month: monthKey, type: "expense" }),
  ]);

  const categoryMap = new Map(categories.map((c) => [c.id, c.name]));
  const spentByCategory = new Map<number, number>();
  for (const tx of monthTransactions) {
    if (tx.category_id !== null) {
      spentByCategory.set(
        tx.category_id,
        (spentByCategory.get(tx.category_id) ?? 0) + tx.amount
      );
    }
  }

  return budgets
    .map((budget) => {
      const spent = spentByCategory.get(budget.category_id) ?? 0;
      const remaining = budget.limit_amount - spent;
      const usagePercent =
        Math.round(((spent * 100) / budget.limit_amount) * 10) / 10;
      return {
        budget_id: budget.id,
        month: budget.month,
        category_id: budget.category_id,
        category_name:
          categoryMap.get(budget.category_id) ??
          `Kategori #${budget.category_id}`,
        limit_amount: budget.limit_amount,
        spent_amount: spent,
        remaining_amount: remaining,
        usage_percent: usagePercent,
      };
    })
    .sort((a, b) => b.usage_percent - a.usage_percent);
}

export async function fetchRecurringBillStatuses(
  monthKey: string,
  options?: { activeOnly?: boolean }
): Promise<RecurringBillStatus[]> {
  const repo = getRepository();
  const [bills, categories, accounts, monthTransactions] = await Promise.all([
    repo.listRecurringBills({ activeOnly: options?.activeOnly }),
    repo.listCategories({ activeOnly: false }),
    repo.listAccounts({ activeOnly: false }),
    repo.listTransactions({ month: monthKey }),
  ]);

  const categoryMap = new Map(categories.map((c) => [c.id, c.name]));
  const accountMap = new Map(accounts.map((a) => [a.id, a.name]));

  const paidMap = new Map<number, Transaction[]>();
  for (const tx of monthTransactions) {
    if (tx.recurring_bill_id !== null) {
      const list = paidMap.get(tx.recurring_bill_id) ?? [];
      list.push(tx);
      paidMap.set(tx.recurring_bill_id, list);
    }
  }

  return bills.map((bill) => {
    const payments = paidMap.get(bill.id) ?? [];
    const paidAmount = payments.reduce((sum, tx) => sum + tx.amount, 0);
    const latestPayment = payments[0] ?? null;
    return {
      bill,
      category_name:
        categoryMap.get(bill.category_id) ?? `Kategori #${bill.category_id}`,
      default_account_name:
        bill.default_account_id !== null
          ? (accountMap.get(bill.default_account_id) ?? null)
          : null,
      month: monthKey,
      is_paid: payments.length > 0,
      paid_amount: paidAmount,
      paid_date: latestPayment ? latestPayment.transaction_date : null,
      transaction_id: latestPayment ? latestPayment.id : null,
    };
  });
}
