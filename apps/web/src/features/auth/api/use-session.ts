import { useQuery } from "@tanstack/react-query";
import { authService } from "@/features/auth/api/auth-service";
import { queryKeys } from "@/lib/query-keys";

export function useSession() {
  return useQuery({
    queryKey: queryKeys.auth.session,
    queryFn: () => authService.getSession(),
  });
}
