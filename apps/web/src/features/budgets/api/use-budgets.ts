import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { budgetService } from "@/features/budgets/api/budget-service";
import { useAppStore } from "@/lib/app-store";
import { queryKeys } from "@/lib/query-keys";
import type { UpsertBudgetInput } from "@/lib/types";

export function useBudgets(monthKey?: string) {
  const activeBookId = useAppStore((s) => s.activeBookId);
  const storeMonth = useAppStore((s) => s.activeMonth);
  const targetMonth = monthKey ?? storeMonth;

  return useQuery({
    queryKey: queryKeys.budgets.statuses(activeBookId, targetMonth),
    queryFn: () => budgetService.getBudgetStatuses(targetMonth),
  });
}

async function invalidateBudgetDependents(
  qc: ReturnType<typeof useQueryClient>,
  bookId: string
) {
  await Promise.all([
    qc.invalidateQueries({ queryKey: queryKeys.budgets.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.dashboard.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.backup.snapshot(bookId) }),
  ]);
}

export function useUpsertBudget() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (input: UpsertBudgetInput) => budgetService.upsertBudget(input),
    onSuccess: () => invalidateBudgetDependents(qc, activeBookId),
  });
}

export function useDeleteBudget() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (budgetId: number) => budgetService.deleteBudget(budgetId),
    onSuccess: () => invalidateBudgetDependents(qc, activeBookId),
  });
}
