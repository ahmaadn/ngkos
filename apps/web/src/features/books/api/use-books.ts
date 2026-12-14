import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { bookService } from "@/features/books/api/book-service";
import { useAppStore } from "@/lib/app-store";
import { queryKeys } from "@/lib/query-keys";
import type { CreateBookInput, UpdateBookInput } from "@/lib/types";

// Ensure initial repository storage matches the persisted activeBookId on startup
bookService.syncActiveBookStorage(useAppStore.getState().activeBookId);

export function useBooks() {
  const activeBookId = useAppStore((s) => s.activeBookId);
  const query = useQuery({
    queryKey: queryKeys.books.all,
    queryFn: () => bookService.listBooks(),
  });

  const books = query.data ?? [];
  const activeBook = books.find((b) => b.id === activeBookId) ?? books[0];

  return {
    ...query,
    books,
    activeBook,
  };
}

export function useSwitchBook() {
  const setActiveBookId = useAppStore((s) => s.setActiveBookId);

  return useMutation({
    mutationFn: (bookId: string) => bookService.switchBook(bookId),
    onSuccess: (target) => {
      setActiveBookId(target.id);
    },
  });
}

export function useCreateBook() {
  const qc = useQueryClient();
  const setActiveBookId = useAppStore((s) => s.setActiveBookId);

  return useMutation({
    mutationFn: (input: CreateBookInput) => bookService.createBook(input),
    onSuccess: async (created) => {
      setActiveBookId(created.id);
      await qc.invalidateQueries({ queryKey: queryKeys.books.all });
    },
  });
}

export function useUpdateBook() {
  const qc = useQueryClient();

  return useMutation({
    mutationFn: ({
      bookId,
      input,
    }: {
      bookId: string;
      input: UpdateBookInput;
    }) => bookService.updateBook(bookId, input),
    onSuccess: async () => {
      await qc.invalidateQueries({ queryKey: queryKeys.books.all });
    },
  });
}

export function useDeleteBook() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);
  const setActiveBookId = useAppStore((s) => s.setActiveBookId);

  return useMutation({
    mutationFn: (bookId: string) =>
      bookService.deleteBook(bookId, activeBookId),
    onSuccess: async (result, deletedBookId) => {
      qc.removeQueries({ queryKey: queryKeys.bookScope(deletedBookId) });
      if (result.nextActiveBook) {
        setActiveBookId(result.nextActiveBook.id);
      }
      await qc.invalidateQueries({ queryKey: queryKeys.books.all });
    },
  });
}
