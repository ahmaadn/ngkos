import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { accountService } from "@/features/accounts/api/account-service";
import { useAppStore } from "@/lib/app-store";
import { queryKeys } from "@/lib/query-keys";
import type { CreateAccountInput, UpdateAccountInput } from "@/lib/types";

export function useAccounts(
  options?: { activeOnly?: boolean },
  queryOptions?: { enabled?: boolean }
) {
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useQuery({
    queryKey: queryKeys.accounts.list(activeBookId, options),
    queryFn: () => accountService.listAccounts(options),
    enabled: queryOptions?.enabled ?? true,
  });
}

export function useAccountBalances(
  options?: { includeInactive?: boolean },
  queryOptions?: { enabled?: boolean }
) {
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useQuery({
    queryKey: queryKeys.accounts.balances(activeBookId, options),
    queryFn: () => accountService.getAccountBalances(options),
    enabled: queryOptions?.enabled ?? true,
  });
}

async function invalidateAccountDependents(
  qc: ReturnType<typeof useQueryClient>,
  bookId: string
) {
  await Promise.all([
    qc.invalidateQueries({ queryKey: queryKeys.accounts.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.dashboard.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.transactions.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.bills.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.plans.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.backup.snapshot(bookId) }),
  ]);
}

export function useCreateAccount() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (input: CreateAccountInput) =>
      accountService.createAccount(input),
    onSuccess: () => invalidateAccountDependents(qc, activeBookId),
  });
}

export function useUpdateAccount() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: UpdateAccountInput }) =>
      accountService.updateAccount(id, input),
    onSuccess: () => invalidateAccountDependents(qc, activeBookId),
  });
}

export function useDeleteAccount() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (id: number) => accountService.deleteAccount(id),
    onSuccess: () => invalidateAccountDependents(qc, activeBookId),
  });
}
