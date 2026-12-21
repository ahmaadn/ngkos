import { Outlet } from "react-router";
import { AppShell } from "@/components/layout/app-shell";
import { BookSwitcher } from "@/features/books/components/book-switcher";
import { NewTransactionDrawer } from "@/features/transactions/components/new-transaction-drawer";

export function RootLayout() {
  return (
    <>
      <AppShell
        renderBookSwitcher={(onBookSelected, collapsed) => (
          <BookSwitcher onBookSelected={onBookSelected} collapsed={collapsed} />
        )}
      >
        <Outlet />
      </AppShell>
      <NewTransactionDrawer />
    </>
  );
}
