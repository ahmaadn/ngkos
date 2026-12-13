import { createBrowserRouter, Navigate } from "react-router";
import { RootLayout } from "@/app/routes/root-layout";

export const router = createBrowserRouter([
  {
    path: "/login",
    lazy: async () => {
      const { LoginRoute } = await import("@/app/routes/login");
      return { Component: LoginRoute };
    },
  },
  {
    element: <RootLayout />,
    children: [
      {
        path: "/",
        lazy: async () => {
          const { DashboardRoute } = await import("@/app/routes/dashboard");
          return { Component: DashboardRoute };
        },
      },
      {
        path: "/transactions",
        lazy: async () => {
          const { TransactionsRoute } = await import(
            "@/app/routes/transactions"
          );
          return { Component: TransactionsRoute };
        },
      },
      {
        path: "/transactions/new",
        lazy: async () => {
          const { NewTransactionRoute } = await import(
            "@/app/routes/transaction-new"
          );
          return { Component: NewTransactionRoute };
        },
      },
      {
        path: "/budgets",
        lazy: async () => {
          const { BudgetsRoute } = await import("@/app/routes/budgets");
          return { Component: BudgetsRoute };
        },
      },
      {
        path: "/bills",
        lazy: async () => {
          const { BillsRoute } = await import("@/app/routes/bills");
          return { Component: BillsRoute };
        },
      },
      {
        path: "/plans",
        lazy: async () => {
          const { PlansRoute } = await import("@/app/routes/plans");
          return { Component: PlansRoute };
        },
      },
      {
        path: "/master-data",
        lazy: async () => {
          const { MasterDataRoute } = await import("@/app/routes/master-data");
          return { Component: MasterDataRoute };
        },
      },
      {
        path: "/settings",
        lazy: async () => {
          const { SettingsRoute } = await import("@/app/routes/settings");
          return { Component: SettingsRoute };
        },
      },
      {
        path: "*",
        element: <Navigate to="/" replace />,
      },
    ],
  },
]);
