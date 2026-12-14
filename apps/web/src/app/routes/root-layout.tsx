import { Outlet } from "react-router";
import { AppShell } from "@/components/layout/app-shell";
import { BookSwitcher } from "@/features/books/components/book-switcher";

export function RootLayout() {
  return (
    <AppShell
      renderBookSwitcher={(onBookSelected) => (
        <BookSwitcher onBookSelected={onBookSelected} />
      )}
    >
      <Outlet />
    </AppShell>
  );
}
