import { useMutation, useQueryClient } from "@tanstack/react-query";
import { authService, type LoginInput } from "@/features/auth/api/auth-service";
import { bookService } from "@/features/books/api/book-service";
import { queryKeys } from "@/lib/query-keys";

export function useLogin() {
  const qc = useQueryClient();

  return useMutation({
    mutationFn: (input: LoginInput) => authService.login(input),
    onSuccess: (session) => {
      qc.setQueryData(queryKeys.auth.session, session);
      void qc.prefetchQuery({
        queryKey: queryKeys.books.all,
        queryFn: () => bookService.listBooks(),
      });
    },
  });
}
