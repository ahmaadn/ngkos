import { Toast } from "@heroui/react";
import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "react-router";
import { router } from "@/app/router";
import { bookService } from "@/features/books/api/book-service";
import { useAppStore } from "@/lib/app-store";
import { queryClient } from "@/lib/query-client";

bookService.syncActiveBookStorage(useAppStore.getState().activeBookId);

export function AppProviders() {
  return (
    <QueryClientProvider client={queryClient}>
      <Toast.Provider placement="bottom end" />
      <RouterProvider router={router} />
    </QueryClientProvider>
  );
}
