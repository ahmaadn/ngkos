import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import { ACTIVE_BOOK_STORAGE_KEY, THEME_STORAGE_KEY } from "@/lib/constants";
import {
  getCurrentMonthKey,
  isValidMonthKey,
  shiftMonthKey,
} from "@/lib/format";
import type { ThemeMode } from "@/lib/types";

const APP_STORE_STORAGE_KEY = "ngkos.web.app_store";

function applyThemeToDocument(mode: ThemeMode): void {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  if (mode === "dark") {
    root.classList.add("dark");
    root.classList.remove("light");
    root.setAttribute("data-theme", "dark");
  } else {
    root.classList.remove("dark");
    root.classList.add("light");
    root.setAttribute("data-theme", "light");
  }
}

function readLegacyTheme(): ThemeMode {
  try {
    const stored = window.localStorage.getItem(THEME_STORAGE_KEY);
    if (stored === "light" || stored === "dark") {
      return stored;
    }
  } catch {
    // Ignore storage access errors
  }
  return "light";
}

function readLegacyActiveBookId(): string {
  try {
    const stored = window.localStorage.getItem(ACTIVE_BOOK_STORAGE_KEY);
    if (stored && stored.trim()) {
      return stored;
    }
  } catch {
    // Ignore storage access errors
  }
  return "default";
}

export interface AppStoreState {
  theme: ThemeMode;
  activeMonth: string;
  activeBookId: string;
  sidebarCollapsed: boolean;
  newTransactionDrawerOpen: boolean;
  setTheme: (mode: ThemeMode) => void;
  toggleTheme: () => void;
  setActiveMonth: (monthKey: string) => void;
  shiftActiveMonth: (delta: number) => void;
  resetActiveMonth: () => void;
  setActiveBookId: (bookId: string) => void;
  toggleSidebar: () => void;
  openNewTransactionDrawer: () => void;
  setNewTransactionDrawerOpen: (open: boolean) => void;
}

const initialTheme = readLegacyTheme();
applyThemeToDocument(initialTheme);

export const useAppStore = create<AppStoreState>()(
  persist(
    (set) => ({
      theme: initialTheme,
      activeMonth: getCurrentMonthKey(),
      activeBookId: readLegacyActiveBookId(),
      sidebarCollapsed: false,
      newTransactionDrawerOpen: false,

      setTheme: (mode) => {
        applyThemeToDocument(mode);
        set({ theme: mode });
      },

      toggleTheme: () =>
        set((state) => {
          const next: ThemeMode = state.theme === "dark" ? "light" : "dark";
          applyThemeToDocument(next);
          return { theme: next };
        }),

      setActiveMonth: (monthKey) => {
        if (isValidMonthKey(monthKey)) {
          set({ activeMonth: monthKey });
        }
      },

      shiftActiveMonth: (delta) =>
        set((state) => ({
          activeMonth: shiftMonthKey(state.activeMonth, delta),
        })),

      resetActiveMonth: () => set({ activeMonth: getCurrentMonthKey() }),

      setActiveBookId: (bookId) => set({ activeBookId: bookId }),

      toggleSidebar: () =>
        set((state) => ({ sidebarCollapsed: !state.sidebarCollapsed })),

      openNewTransactionDrawer: () => set({ newTransactionDrawerOpen: true }),

      setNewTransactionDrawerOpen: (open) =>
        set({ newTransactionDrawerOpen: open }),
    }),
    {
      name: APP_STORE_STORAGE_KEY,
      storage: createJSONStorage(() => window.localStorage),
      partialize: (state) => ({
        theme: state.theme,
        activeBookId: state.activeBookId,
        sidebarCollapsed: state.sidebarCollapsed,
      }),
      onRehydrateStorage: () => (state) => {
        if (state) {
          applyThemeToDocument(state.theme);
        }
      },
    }
  )
);
