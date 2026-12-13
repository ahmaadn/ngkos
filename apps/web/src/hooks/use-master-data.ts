import { useQuery } from "@tanstack/react-query";
import { useAppStore } from "@/lib/app-store";
import { queryKeys } from "@/lib/query-keys";
import { fetchAccountBalances } from "@/lib/storage/account-balances";
import { getRepository } from "@/lib/storage/repository-provider";
import type { CategoryType } from "@/lib/types";

export function useAccounts(options?: { activeOnly?: boolean }) {
  const bookId = useAppStore((s) => s.activeBookId);
  return useQuery({
    queryKey: queryKeys.accounts.list(bookId, options),
    queryFn: () => getRepository().listAccounts(options),
  });
}

export function useAccountBalances(options?: { includeInactive?: boolean }) {
  const bookId = useAppStore((s) => s.activeBookId);
  return useQuery({
    queryKey: queryKeys.accounts.balances(bookId, options),
    queryFn: () => fetchAccountBalances(options),
  });
}

export function useCategories(options?: {
  type?: CategoryType;
  activeOnly?: boolean;
}) {
  const bookId = useAppStore((s) => s.activeBookId);
  return useQuery({
    queryKey: queryKeys.categories.list(bookId, options),
    queryFn: () => getRepository().listCategories(options),
  });
}
