import { createBrowserRouter, Navigate } from "react-router";
import { AuthLayout } from "@/app/routes/auth-layout";
import { ForgotPasswordRoute } from "@/app/routes/forgot-password";
import { LoginRoute } from "@/app/routes/login";
import { LogoutRoute } from "@/app/routes/logout";
import { ProtectedLayout } from "@/app/routes/protected-layout";
import { RegisterRoute } from "@/app/routes/register";
import { ResetPasswordRoute } from "@/app/routes/reset-password";
import { RootLayout } from "@/app/routes/root-layout";
import { SelectBooks } from "@/app/routes/select-books";
import { SplitLayout } from "@/app/routes/split-layout";

export const router = createBrowserRouter([
  {
    element: <SplitLayout />,
    children: [
      {
        element: <AuthLayout />,
        children: [
          {
            path: "/register",
            element: <RegisterRoute />,
          },
          {
            path: "/login",
            element: <LoginRoute />,
          },
          {
            path: "/forgot-password",
            element: <ForgotPasswordRoute />,
          },
          {
            path: "/reset-password",
            element: <ResetPasswordRoute />,
          },
        ],
      },
      {
        element: <ProtectedLayout fullScreen={false} />,
        children: [
          {
            path: "/select-books",
            element: <SelectBooks />,
          },
        ],
      },
      {
        path: "/logout",
        element: <LogoutRoute />,
      },
    ],
  },
  {
    element: <ProtectedLayout />,
    children: [
      {
        element: <RootLayout />,
        children: [
          {
            path: "/",
            lazy: async () => {
              const { DashboardRoute } = await import(
                "@/app/routes/dashboard"
              );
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
              const { MasterDataRoute } = await import(
                "@/app/routes/master-data"
              );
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
    ],
  },
]);
