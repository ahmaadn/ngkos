import { ArrowLeftRight, LayoutDashboard, PieChart, ReceiptText, Settings, ShoppingBag, WalletCards } from "lucide-react";

export interface NavItem {
  to: string;
  label: string;
  shortLabel: string;
  icon: typeof LayoutDashboard;
}

export interface NavGroup {
  title: string;
  items: readonly NavItem[];
}

export const NAV_GROUPS: readonly NavGroup[] = [
  {
    title: "Utama",
    items: [
      {
        to: "/",
        label: "Ringkasan",
        shortLabel: "Ringkas",
        icon: LayoutDashboard,
      },
      {
        to: "/transactions",
        label: "Transaksi",
        shortLabel: "Transaksi",
        icon: ArrowLeftRight,
      },
    ],
  },
  {
    title: "Perencanaan",
    items: [
      {
        to: "/budgets",
        label: "Anggaran",
        shortLabel: "Anggaran",
        icon: PieChart,
      },
      {
        to: "/bills",
        label: "Tagihan Rutin",
        shortLabel: "Tagihan",
        icon: ReceiptText,
      },
      {
        to: "/plans",
        label: "Rencana Beli",
        shortLabel: "Rencana",
        icon: ShoppingBag,
      },
    ],
  },
  {
    title: "Sistem",
    items: [
      {
        to: "/master-data",
        label: "Akun & Kategori",
        shortLabel: "Akun",
        icon: WalletCards,
      },
      {
        to: "/settings",
        label: "Pengaturan",
        shortLabel: "Atur",
        icon: Settings,
      },
    ],
  },
];

export const ALL_NAV_ITEMS: readonly NavItem[] = NAV_GROUPS.flatMap((g) => g.items);
export const MOBILE_LEFT_PATHS = new Set(["/", "/transactions"]);
export const MOBILE_RIGHT_PATHS = new Set(["/budgets"]);
