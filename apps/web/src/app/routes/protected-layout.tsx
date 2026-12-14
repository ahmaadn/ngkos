import { Navigate, Outlet } from "react-router";
import { Spinner } from "@heroui/react";
import { useOnboarding } from "@/features/auth/api/use-onboarding";
import { useSession } from "@/features/auth/api/use-session";

export interface ProtectedLayoutProps {
  fullScreen?: boolean;
}

export function ProtectedLayout({ fullScreen = true }: ProtectedLayoutProps) {
  const sessionQuery = useSession();
  const onboardingQuery = useOnboarding();

  if (sessionQuery.isLoading) {
    if (!fullScreen) {
      return (
        <div className="flex flex-col items-center justify-center gap-3 py-12">
          <Spinner size="md" />
          <p className="text-xs text-muted">Memuat sesi akun...</p>
        </div>
      );
    }

    return (
      <div className="flex min-h-screen items-center justify-center bg-background text-foreground">
        <div className="flex flex-col items-center gap-3">
          <Spinner size="md" />
          <p className="text-sm text-muted">Memuat sesi akun...</p>
        </div>
      </div>
    );
  }

  if (!sessionQuery.data) {
    const target = onboardingQuery.data?.needs_onboarding
      ? "/register"
      : "/login";
    return <Navigate to={target} replace />;
  }

  return <Outlet />;
}
