import { useQuery } from "@tanstack/react-query";
import { authService } from "@/features/auth/api/auth-service";
import { queryKeys } from "@/lib/query-keys";

export function useOnboarding() {
  return useQuery({
    queryKey: queryKeys.auth.onboarding,
    queryFn: () => authService.getOnboardingStatus(),
    staleTime: 1000 * 30,
  });
}
