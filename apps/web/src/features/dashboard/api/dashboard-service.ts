import { DEFAULT_FALLBACK_CATEGORY_NAME } from "@/lib/constants";
import { getDaysElapsedInMonth, getMonthStartDate } from "@/lib/format";
import { fetchAccountBalances } from "@/lib/storage/account-balances";
import {
  fetchBudgetStatuses,
  fetchRecurringBillStatuses,
} from "@/lib/storage/aggregations";
import { getRepository } from "@/lib/storage/repository-provider";
import type { CategoryBreakdownItem, DashboardSummary } from "@/lib/types";

export const dashboardService = {
  async getDashboardSummary(monthKey: string): Promise<DashboardSummary> {
    const repo = getRepository();
    const [
      accountBalances,
      allTransactions,
      categories,
      budgetStatuses,
      dueBills,
      plans,
    ] = await Promise.all([
      fetchAccountBalances({ includeInactive: false }),
      repo.listTransactions(),
      repo.listCategories({ activeOnly: false }),
      fetchBudgetStatuses(monthKey),
      fetchRecurringBillStatuses(monthKey, { activeOnly: true }),
      repo.listPlans(),
    ]);

    const categoryMap = new Map(categories.map((c) => [c.id, c.name]));
    const monthStart = getMonthStartDate(monthKey);
    const activeAccountIds = new Set(accountBalances.map((a) => a.id));

    let openingBalance = accountBalances.reduce(
      (sum, acc) => sum + acc.initial_balance,
      0
    );
    let totalIncome = 0;
    let totalExpense = 0;
    const expenseTotals = new Map<
      number | null,
      { name: string; amount: number }
    >();

    for (const tx of allTransactions) {
      if (tx.transaction_date < monthStart) {
        if (tx.type === "income" && activeAccountIds.has(tx.account_id)) {
          openingBalance += tx.amount;
        } else if (
          tx.type === "expense" &&
          activeAccountIds.has(tx.account_id)
        ) {
          openingBalance -= tx.amount;
        } else if (tx.type === "transfer") {
          if (activeAccountIds.has(tx.account_id)) openingBalance -= tx.amount;
          if (
            tx.to_account_id !== null &&
            activeAccountIds.has(tx.to_account_id)
          ) {
            openingBalance += tx.amount;
          }
        }
        continue;
      }

      if (!tx.transaction_date.startsWith(`${monthKey}-`)) {
        continue;
      }

      if (tx.type === "income") {
        totalIncome += tx.amount;
      } else if (tx.type === "expense") {
        totalExpense += tx.amount;
        const catId = tx.category_id;
        const catName =
          catId !== null
            ? (categoryMap.get(catId) ?? DEFAULT_FALLBACK_CATEGORY_NAME)
            : DEFAULT_FALLBACK_CATEGORY_NAME;
        const current = expenseTotals.get(catId) ?? {
          name: catName,
          amount: 0,
        };
        current.amount += tx.amount;
        expenseTotals.set(catId, current);
      }
    }

    const totalActiveBalance = accountBalances.reduce(
      (sum, acc) => sum + acc.current_balance,
      0
    );
    const netCashflow = totalIncome - totalExpense;
    const elapsedDays = getDaysElapsedInMonth(monthKey);
    const dailyAverageExpense = Math.floor(totalExpense / elapsedDays);
    const estimatedDaysRemaining =
      dailyAverageExpense > 0 && totalActiveBalance > 0
        ? Math.floor(totalActiveBalance / dailyAverageExpense)
        : null;

    const expenseByCategory: CategoryBreakdownItem[] = Array.from(
      expenseTotals.entries()
    )
      .map(([categoryId, data]) => ({
        category_id: categoryId,
        category_name: data.name,
        amount: data.amount,
        percent:
          totalExpense > 0
            ? Math.round(((data.amount * 100) / totalExpense) * 10) / 10
            : 0,
      }))
      .sort(
        (a, b) =>
          b.amount - a.amount ||
          a.category_name.localeCompare(b.category_name)
      );

    let plannedCount = 0;
    let plannedMinTotal = 0;
    let plannedMaxTotal = 0;
    for (const plan of plans) {
      if (plan.status === "planned") {
        plannedCount += 1;
        plannedMinTotal += plan.min_budget;
        plannedMaxTotal += plan.max_budget ?? plan.min_budget;
      }
    }

    return {
      month: monthKey,
      total_active_balance: totalActiveBalance,
      opening_balance: openingBalance,
      total_income: totalIncome,
      total_expense: totalExpense,
      net_cashflow: netCashflow,
      daily_average_expense: dailyAverageExpense,
      estimated_days_remaining: estimatedDaysRemaining,
      account_balances: accountBalances,
      expense_by_category: expenseByCategory,
      budget_statuses: budgetStatuses,
      due_bills: dueBills,
      active_plans: {
        planned_count: plannedCount,
        planned_min_total: plannedMinTotal,
        planned_max_total: plannedMaxTotal,
      },
    };
  },
};
