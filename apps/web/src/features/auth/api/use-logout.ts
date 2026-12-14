import { useMutation, useQueryClient } from "@tanstack/react-query";
import { authService } from "@/features/auth/api/auth-service";
import { useAppStore } from "@/lib/app-store";

export function useLogout() {
  const qc = useQueryClient();
  const setActiveBookId = useAppStore((s) => s.setActiveBookId);

  return useMutation({
    mutationFn: () => authService.logout(),
    onSettled: () => {
      qc.clear();
      setActiveBookId("default");
    },
  });
}
