import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { categoryService } from "@/features/accounts/api/category-service";
import { useAppStore } from "@/lib/app-store";
import { queryKeys } from "@/lib/query-keys";
import type {
  CategoryType,
  CreateCategoryInput,
  UpdateCategoryInput,
} from "@/lib/types";

export function useCategories(
  options?: { type?: CategoryType; activeOnly?: boolean },
  queryOptions?: { enabled?: boolean }
) {
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useQuery({
    queryKey: queryKeys.categories.list(activeBookId, options),
    queryFn: () => categoryService.listCategories(options),
    enabled: queryOptions?.enabled ?? true,
  });
}

async function invalidateCategoryDependents(
  qc: ReturnType<typeof useQueryClient>,
  bookId: string
) {
  await Promise.all([
    qc.invalidateQueries({ queryKey: queryKeys.categories.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.dashboard.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.transactions.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.budgets.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.bills.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.plans.all(bookId) }),
    qc.invalidateQueries({ queryKey: queryKeys.backup.snapshot(bookId) }),
  ]);
}

export function useCreateCategory() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (input: CreateCategoryInput) =>
      categoryService.createCategory(input),
    onSuccess: () => invalidateCategoryDependents(qc, activeBookId),
  });
}

export function useUpdateCategory() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: ({ id, input }: { id: number; input: UpdateCategoryInput }) =>
      categoryService.updateCategory(id, input),
    onSuccess: () => invalidateCategoryDependents(qc, activeBookId),
  });
}

export function useDeleteCategory() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (id: number) => categoryService.deleteCategory(id),
    onSuccess: () => invalidateCategoryDependents(qc, activeBookId),
  });
}
