import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { Toast, toast } from "@heroui/react";
import { THEME_STORAGE_KEY } from "../config/constants";
import type { ThemeMode } from "../types/schema";
import {
  getCurrentMonthKey,
  isValidMonthKey,
  shiftMonthKey,
} from "../utils/date";

export type ToastTone = "success" | "warning" | "danger" | "info";

interface AppContextValue {
  activeMonth: string;
  setActiveMonth: (monthKey: string) => void;
  shiftActiveMonth: (delta: number) => void;
  resetActiveMonth: () => void;
  theme: ThemeMode;
  setTheme: (mode: ThemeMode) => void;
  toggleTheme: () => void;
  dataVersion: number;
  notifyDataChanged: () => void;
  showToast: (message: string, tone?: ToastTone) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

function resolveInitialTheme(): ThemeMode {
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

function applyThemeToDocument(mode: ThemeMode): void {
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

export function AppProvider({ children }: { children: ReactNode }) {
  const [activeMonth, setActiveMonthState] = useState<string>(() =>
    getCurrentMonthKey()
  );
  const [theme, setThemeState] = useState<ThemeMode>(() =>
    resolveInitialTheme()
  );
  const [dataVersion, setDataVersion] = useState(0);

  useEffect(() => {
    applyThemeToDocument(theme);
    try {
      window.localStorage.setItem(THEME_STORAGE_KEY, theme);
    } catch {
      // Ignore storage access errors
    }
  }, [theme]);

  const setActiveMonth = useCallback((monthKey: string) => {
    if (isValidMonthKey(monthKey)) {
      setActiveMonthState(monthKey);
    }
  }, []);

  const shiftActiveMonth = useCallback((delta: number) => {
    setActiveMonthState((prev) => shiftMonthKey(prev, delta));
  }, []);

  const resetActiveMonth = useCallback(() => {
    setActiveMonthState(getCurrentMonthKey());
  }, []);

  const setTheme = useCallback((mode: ThemeMode) => {
    setThemeState(mode);
  }, []);

  const toggleTheme = useCallback(() => {
    setThemeState((prev) => (prev === "dark" ? "light" : "dark"));
  }, []);

  const notifyDataChanged = useCallback(() => {
    setDataVersion((v) => v + 1);
  }, []);

  const showToast = useCallback(
    (message: string, tone: ToastTone = "success") => {
      if (tone === "success") {
        toast.success(message);
      } else if (tone === "warning") {
        toast.warning(message);
      } else if (tone === "danger") {
        toast.danger(message);
      } else {
        toast.info(message);
      }
    },
    []
  );

  return (
    <AppContext.Provider
      value={{
        activeMonth,
        setActiveMonth,
        shiftActiveMonth,
        resetActiveMonth,
        theme,
        setTheme,
        toggleTheme,
        dataVersion,
        notifyDataChanged,
        showToast,
      }}
    >
      <Toast.Provider placement="bottom end" />
      {children}
    </AppContext.Provider>
  );
}

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) {
    throw new Error("useApp must be used inside AppProvider");
  }
  return ctx;
}
