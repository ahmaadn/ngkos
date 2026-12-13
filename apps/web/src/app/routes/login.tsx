import { useNavigate } from "react-router";
import { LoginForm } from "@/features/auth/components/login-form";

export function LoginRoute() {
  const navigate = useNavigate();

  return (
    <div className="flex min-h-screen items-center justify-center bg-background p-4">
      <LoginForm onSuccess={() => navigate("/")} />
    </div>
  );
}
