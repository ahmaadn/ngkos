import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { transactionService } from "@/features/transactions/api/transaction-service";
import { useAppStore } from "@/lib/app-store";
import { queryKeys } from "@/lib/query-keys";
import type {
  CreateTransactionInput,
  TransactionFilter,
  UpdateTransactionInput,
} from "@/lib/types";

export function useTransactions(filter: TransactionFilter = {}) {
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useQuery({
    queryKey: queryKeys.transactions.list(activeBookId, filter),
    queryFn: () => transactionService.listTransactionDetails(filter),
  });
}

export function useMonthlySummaries() {
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useQuery({
    queryKey: queryKeys.transactions.monthlySummaries(activeBookId),
    queryFn: () => transactionService.listMonthlySummaries(),
  });
}

async function invalidateTransactionDependents(
  qc: ReturnType<typeof useQueryClient>,
  bookId: string
) {
  await Promise.all([
    qc.invalidateQueries({ queryKey: queryKeys.transactions.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.accounts.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.budgets.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.bills.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.dashboard.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.backup.snapshot(bookId) }),
  ]);
}

export function useCreateTransaction() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (input: CreateTransactionInput) =>
      transactionService.createTransaction(input),
    onSuccess: () => invalidateTransactionDependents(qc, activeBookId),
  });
}

export function useUpdateTransaction() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: ({
      id,
      input,
    }: {
      id: number;
      input: UpdateTransactionInput;
    }) => transactionService.updateTransaction(id, input),
    onSuccess: () => invalidateTransactionDependents(qc, activeBookId),
  });
}

export function useDeleteTransaction() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (id: number) => transactionService.deleteTransaction(id),
    onSuccess: () => invalidateTransactionDependents(qc, activeBookId),
  });
}
