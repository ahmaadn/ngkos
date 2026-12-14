import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  authService,
  type RegisterInput,
} from "@/features/auth/api/auth-service";
import { bookService } from "@/features/books/api/book-service";
import { queryKeys } from "@/lib/query-keys";

export function useRegister() {
  const qc = useQueryClient();

  return useMutation({
    mutationFn: (input: RegisterInput) => authService.register(input),
    onSuccess: (session) => {
      qc.setQueryData(queryKeys.auth.session, session);
      qc.setQueryData(queryKeys.auth.onboarding, {
        needs_onboarding: false,
        has_users: true,
      });
      void qc.prefetchQuery({
        queryKey: queryKeys.books.all,
        queryFn: () => bookService.listBooks(),
      });
    },
  });
}
