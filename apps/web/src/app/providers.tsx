import { useEffect } from "react";
import { Toast } from "@heroui/react";
import { QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "react-router";
import { router } from "@/app/router";
import { bookService } from "@/features/books/api/book-service";
import { setUnauthorizedHandler } from "@/lib/api/client";
import { useAppStore } from "@/lib/app-store";
import { queryClient } from "@/lib/query-client";

bookService.syncActiveBookStorage(useAppStore.getState().activeBookId);

const PUBLIC_AUTH_PATHS = new Set([
  "/login",
  "/register",
  "/forgot-password",
  "/reset-password",
  "/logout",
]);

export function AppProviders() {
  useEffect(() => {
    setUnauthorizedHandler(() => {
      const currentPath = router.state.location.pathname;
      if (!PUBLIC_AUTH_PATHS.has(currentPath)) {
        void router.navigate("/logout", { replace: true });
      }
    });
    return () => setUnauthorizedHandler(null);
  }, []);

  return (
    <QueryClientProvider client={queryClient}>
      <Toast.Provider placement="bottom end" />
      <RouterProvider router={router} />
    </QueryClientProvider>
  );
}
