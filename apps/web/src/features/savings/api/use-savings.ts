import { useQuery } from "@tanstack/react-query";
import { useAppStore } from "@/lib/app-store";
import { queryKeys } from "@/lib/query-keys";

export interface SavingsGoalSummary {
  id: string;
  name: string;
  targetAmount: number;
  currentAmount: number;
}

export function useSavings() {
  const bookId = useAppStore((s) => s.activeBookId);
  return useQuery({
    queryKey: queryKeys.savings.all(bookId),
    queryFn: async (): Promise<SavingsGoalSummary[]> => [],
  });
}
