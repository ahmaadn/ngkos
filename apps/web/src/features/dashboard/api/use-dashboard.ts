import { useQuery } from "@tanstack/react-query";
import { dashboardService } from "@/features/dashboard/api/dashboard-service";
import { useAppStore } from "@/lib/app-store";
import { queryKeys } from "@/lib/query-keys";

export function useDashboardSummary(monthKey?: string) {
  const activeBookId = useAppStore((s) => s.activeBookId);
  const storeMonth = useAppStore((s) => s.activeMonth);
  const targetMonth = monthKey ?? storeMonth;

  return useQuery({
    queryKey: queryKeys.dashboard.summary(activeBookId, targetMonth),
    queryFn: () => dashboardService.getDashboardSummary(targetMonth),
  });
}
