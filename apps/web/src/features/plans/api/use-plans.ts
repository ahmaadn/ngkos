import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { planService } from "@/features/plans/api/plan-service";
import { useAppStore } from "@/lib/app-store";
import { queryKeys } from "@/lib/query-keys";
import type {
  CreatePlanGroupInput,
  CreatePlanInput,
  MarkPlanBoughtInput,
  PlanFilter,
  UpdatePlanGroupInput,
  UpdatePlanInput,
} from "@/lib/types";

export function usePlanGroups(
  options?: { includeArchived?: boolean },
  queryOptions?: { enabled?: boolean }
) {
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useQuery({
    queryKey: queryKeys.plans.groups(activeBookId, options),
    queryFn: () => planService.listPlanGroups(options),
    enabled: queryOptions?.enabled ?? true,
  });
}

export function usePlanGroupSummaries() {
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useQuery({
    queryKey: queryKeys.plans.groupSummaries(activeBookId),
    queryFn: () => planService.getPlanGroupSummaries(),
  });
}

export function usePlans(filter: PlanFilter = {}) {
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useQuery({
    queryKey: queryKeys.plans.details(activeBookId, filter),
    queryFn: () => planService.listPlanDetails(filter),
  });
}

async function invalidatePlanDependents(
  qc: ReturnType<typeof useQueryClient>,
  bookId: string,
  includeDashboard = true
) {
  const tasks = [
    qc.invalidateQueries({ queryKey: queryKeys.plans.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.backup.snapshot(bookId) }),
  ];
  if (includeDashboard) {
    tasks.push(
      qc.invalidateQueries({ queryKey: queryKeys.dashboard.all(bookId) })
    );
  }
  await Promise.all(tasks);
}

export function useCreatePlanGroup() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (input: CreatePlanGroupInput) =>
      planService.createPlanGroup(input),
    onSuccess: () => invalidatePlanDependents(qc, activeBookId, false),
  });
}

export function useUpdatePlanGroup() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: ({
      id,
      input,
    }: {
      id: number;
      input: UpdatePlanGroupInput;
    }) => planService.updatePlanGroup(id, input),
    onSuccess: () => invalidatePlanDependents(qc, activeBookId, false),
  });
}

export function useDeletePlanGroup() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (id: number) => planService.deletePlanGroup(id),
    onSuccess: () => invalidatePlanDependents(qc, activeBookId, false),
  });
}

export function useCreatePlan() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (input: CreatePlanInput) => planService.createPlan(input),
    onSuccess: () => invalidatePlanDependents(qc, activeBookId),
  });
}

export function useUpdatePlan() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: UpdatePlanInput }) =>
      planService.updatePlan(id, input),
    onSuccess: () => invalidatePlanDependents(qc, activeBookId),
  });
}

export function useDeletePlan() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (id: number) => planService.deletePlan(id),
    onSuccess: () => invalidatePlanDependents(qc, activeBookId),
  });
}

export function useMarkPlanBought() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: ({
      planId,
      input,
    }: {
      planId: number;
      input: MarkPlanBoughtInput;
    }) => planService.markPlanBought(planId, input),
    onSuccess: async () => {
      await Promise.all([
        invalidatePlanDependents(qc, activeBookId),
        qc.invalidateQueries({
          queryKey: queryKeys.transactions.all(activeBookId),
        }),
        qc.invalidateQueries({ queryKey: queryKeys.accounts.all(activeBookId) }),
        qc.invalidateQueries({ queryKey: queryKeys.budgets.all(activeBookId) }),
      ]);
    },
  });
}

export function useMarkPlanSkipped() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: ({ planId, reason }: { planId: number; reason?: string }) =>
      planService.markPlanSkipped(planId, reason),
    onSuccess: () => invalidatePlanDependents(qc, activeBookId),
  });
}

export function useReopenPlan() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (planId: number) => planService.reopenPlan(planId),
    onSuccess: () => invalidatePlanDependents(qc, activeBookId),
  });
}
