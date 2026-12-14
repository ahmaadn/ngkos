import { useMutation } from "@tanstack/react-query";
import {
  authService,
  type PasswordResetConfirmInput,
} from "@/features/auth/api/auth-service";

export function useRequestPasswordReset() {
  return useMutation({
    mutationFn: (email: string) => authService.requestPasswordReset(email),
  });
}

export function useConfirmPasswordReset() {
  return useMutation({
    mutationFn: (input: PasswordResetConfirmInput) =>
      authService.confirmPasswordReset(input),
  });
}
