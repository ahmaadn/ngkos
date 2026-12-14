import { useNavigate } from "react-router";
import { LoginForm } from "@/features/auth/components/login-form";

export function LoginRoute() {
  const navigate = useNavigate();

  return (
    <LoginForm onSuccess={() => navigate("/select-books", { replace: true })} />
  );
}
