import { fetchBudgetStatuses } from "@/lib/storage/aggregations";
import { getRepository } from "@/lib/storage/repository-provider";
import type { BudgetStatus, UpsertBudgetInput } from "@/lib/types";

export const budgetService = {
  async getBudgetStatuses(monthKey: string): Promise<BudgetStatus[]> {
    return fetchBudgetStatuses(monthKey);
  },

  async upsertBudget(input: UpsertBudgetInput): Promise<BudgetStatus> {
    const saved = await getRepository().upsertBudget(input);
    const statuses = await this.getBudgetStatuses(saved.month);
    const found = statuses.find((s) => s.budget_id === saved.id);
    if (!found) {
      throw new Error("Gagal memuat status anggaran terbaru.");
    }
    return found;
  },

  async deleteBudget(budgetId: number): Promise<void> {
    return getRepository().deleteBudget(budgetId);
  },
};
