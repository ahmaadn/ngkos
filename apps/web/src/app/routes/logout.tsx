import { useEffect } from "react";
import { useNavigate } from "react-router";
import { Spinner } from "@heroui/react";
import { useQueryClient } from "@tanstack/react-query";
import { authService } from "@/features/auth/api/auth-service";
import { useAppStore } from "@/lib/app-store";
import { queryKeys } from "@/lib/query-keys";

export function LogoutRoute() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const setActiveBookId = useAppStore((s) => s.setActiveBookId);

  useEffect(() => {
    let active = true;

    async function performLogout() {
      try {
        await authService.logout();
      } finally {
        qc.clear();
        setActiveBookId("default");
        let target = "/login";
        try {
          const onboarding = await authService.getOnboardingStatus();
          qc.setQueryData(queryKeys.auth.onboarding, onboarding);
          if (onboarding.needs_onboarding) {
            target = "/register";
          }
        } catch {
          // Fallback to /login if onboarding check fails
        }
        if (active) {
          navigate(target, { replace: true });
        }
      }
    }

    void performLogout();
    return () => {
      active = false;
    };
  }, [navigate, qc, setActiveBookId]);

  return (
    <div className="flex flex-col items-center justify-center gap-3 py-12">
      <Spinner size="md" />
      <p className="text-xs text-muted">Mengakhiri sesi...</p>
    </div>
  );
}
