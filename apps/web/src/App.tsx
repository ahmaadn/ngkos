import { BrowserRouter, Navigate, Route, Routes } from "react-router";
import { Layout } from "./layouts/default/layout";
import { AppProvider } from "./context/AppContext";
import { BillsPage } from "./pages/BillsPage";
import { BudgetsPage } from "./pages/BudgetsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { MasterDataPage } from "./pages/MasterDataPage";
import { NewTransactionPage } from "./pages/NewTransactionPage";
import { PlansPage } from "./pages/PlansPage";
import { SettingsPage } from "./pages/SettingsPage";
import { TransactionsPage } from "./pages/TransactionsPage";

export function App() {
  return (
    <AppProvider>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<DashboardPage />} />
            <Route path="/transactions" element={<TransactionsPage />} />
            <Route path="/transactions/new" element={<NewTransactionPage />} />
            <Route path="/budgets" element={<BudgetsPage />} />
            <Route path="/bills" element={<BillsPage />} />
            <Route path="/plans" element={<PlansPage />} />
            <Route path="/master-data" element={<MasterDataPage />} />
            <Route path="/settings" element={<SettingsPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </AppProvider>
  );
}

export default App;
