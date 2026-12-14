import { Navigate, Outlet, useLocation } from "react-router";
import { Spinner } from "@heroui/react";
import { useOnboarding } from "@/features/auth/api/use-onboarding";
import { useSession } from "@/features/auth/api/use-session";

export function AuthLayout() {
  const location = useLocation();
  const sessionQuery = useSession();
  const onboardingQuery = useOnboarding();

  if (sessionQuery.isLoading || onboardingQuery.isLoading) {
    return (
      <div className="flex flex-col items-center justify-center gap-3 py-12">
        <Spinner size="md" />
        <p className="text-xs text-muted">Memeriksa status akun...</p>
      </div>
    );
  }

  if (sessionQuery.data) {
    return <Navigate to="/select-books" replace />;
  }

  const needsOnboarding = onboardingQuery.data?.needs_onboarding ?? false;
  if (needsOnboarding && location.pathname === "/login") {
    return <Navigate to="/register" replace />;
  }
  if (!needsOnboarding && location.pathname === "/register") {
    return <Navigate to="/login" replace />;
  }

  return <Outlet />;
}
