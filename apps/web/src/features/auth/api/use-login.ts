import { useMutation, useQueryClient } from "@tanstack/react-query";
import { authService, type LoginInput } from "@/features/auth/api/auth-service";
import { queryKeys } from "@/lib/query-keys";

export function useLogin() {
  const qc = useQueryClient();

  return useMutation({
    mutationFn: (input: LoginInput) => authService.login(input),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: queryKeys.auth.session });
    },
  });
}
