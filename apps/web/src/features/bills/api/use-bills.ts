import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { billService } from "@/features/bills/api/bill-service";
import { useAppStore } from "@/lib/app-store";
import { queryKeys } from "@/lib/query-keys";
import type {
  CreateRecurringBillInput,
  PayRecurringBillInput,
  UpdateRecurringBillInput,
} from "@/lib/types";

export function useBills(
  monthKey?: string,
  options?: { activeOnly?: boolean }
) {
  const activeBookId = useAppStore((s) => s.activeBookId);
  const storeMonth = useAppStore((s) => s.activeMonth);
  const targetMonth = monthKey ?? storeMonth;

  return useQuery({
    queryKey: queryKeys.bills.statuses(activeBookId, targetMonth, options),
    queryFn: () => billService.getRecurringBillStatuses(targetMonth, options),
  });
}

async function invalidateBillDependents(
  qc: ReturnType<typeof useQueryClient>,
  bookId: string
) {
  await Promise.all([
    qc.invalidateQueries({ queryKey: queryKeys.bills.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.dashboard.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.transactions.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.backup.snapshot(bookId) }),
  ]);
}

export function useCreateBill() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (input: CreateRecurringBillInput) =>
      billService.createRecurringBill(input),
    onSuccess: () => invalidateBillDependents(qc, activeBookId),
  });
}

export function useUpdateBill() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: ({
      id,
      input,
    }: {
      id: number;
      input: UpdateRecurringBillInput;
    }) => billService.updateRecurringBill(id, input),
    onSuccess: () => invalidateBillDependents(qc, activeBookId),
  });
}

export function useDeleteBill() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (id: number) => billService.deleteRecurringBill(id),
    onSuccess: () => invalidateBillDependents(qc, activeBookId),
  });
}

export function usePayBill() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (input: PayRecurringBillInput) =>
      billService.payRecurringBill(input),
    onSuccess: async () => {
      await Promise.all([
        invalidateBillDependents(qc, activeBookId),
        qc.invalidateQueries({ queryKey: queryKeys.accounts.all(activeBookId) }),
        qc.invalidateQueries({ queryKey: queryKeys.budgets.all(activeBookId) }),
      ]);
    },
  });
}
