import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { Toast, toast } from "@heroui/react";
import {
  ACTIVE_BOOK_STORAGE_KEY,
  BOOKS_STORAGE_KEY,
  STORAGE_KEY,
  THEME_STORAGE_KEY,
} from "../config/constants";
import { ngkosService } from "../services/ngkosService";
import type {
  Book,
  BookColor,
  CreateBookInput,
  ThemeMode,
  UpdateBookInput,
} from "../types/schema";
import {
  getCurrentMonthKey,
  getNowTimestamp,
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
  books: Book[];
  activeBook: Book;
  switchBook: (bookId: string) => void;
  createBook: (input: CreateBookInput) => Book;
  updateBook: (bookId: string, input: UpdateBookInput) => void;
  deleteBook: (bookId: string) => void;
  dataVersion: number;
  notifyDataChanged: () => void;
  showToast: (message: string, tone?: ToastTone) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

function slugifyBookName(name: string): string {
  const slug = name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
  return slug || "buku";
}

function createDefaultBook(): Book {
  return {
    id: "default",
    name: "Buku Kos",
    slug: "ngkos",
    color: "blue",
    storageKey: STORAGE_KEY,
    created_at: getNowTimestamp(),
  };
}

function loadInitialBooks(): Book[] {
  try {
    const raw = window.localStorage.getItem(BOOKS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as unknown;
      if (Array.isArray(parsed) && parsed.length > 0) {
        return parsed.filter(
          (item): item is Book =>
            typeof item === "object" &&
            item !== null &&
            typeof (item as Book).id === "string" &&
            typeof (item as Book).name === "string" &&
            typeof (item as Book).storageKey === "string"
        );
      }
    }
  } catch {
    // Ignore storage access or parse errors
  }
  const seed = [createDefaultBook()];
  try {
    window.localStorage.setItem(BOOKS_STORAGE_KEY, JSON.stringify(seed));
  } catch {
    // Ignore storage access errors
  }
  return seed;
}

function resolveInitialActiveBookId(books: Book[]): string {
  try {
    const stored = window.localStorage.getItem(ACTIVE_BOOK_STORAGE_KEY);
    if (stored && books.some((b) => b.id === stored)) {
      return stored;
    }
  } catch {
    // Ignore storage access errors
  }
  return books[0].id;
}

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
  const [books, setBooks] = useState<Book[]>(() => loadInitialBooks());
  const [activeBookId, setActiveBookId] = useState<string>(() => {
    const initialBooks = loadInitialBooks();
    const initialId = resolveInitialActiveBookId(initialBooks);
    const initialBook =
      initialBooks.find((b) => b.id === initialId) ?? initialBooks[0];
    ngkosService.switchBookStorage(initialBook.storageKey);
    return initialBook.id;
  });
  const [dataVersion, setDataVersion] = useState(0);

  const activeBook = books.find((b) => b.id === activeBookId) ?? books[0];

  useEffect(() => {
    try {
      window.localStorage.setItem(BOOKS_STORAGE_KEY, JSON.stringify(books));
    } catch {
      // Ignore storage access errors
    }
  }, [books]);

  useEffect(() => {
    try {
      window.localStorage.setItem(ACTIVE_BOOK_STORAGE_KEY, activeBook.id);
    } catch {
      // Ignore storage access errors
    }
  }, [activeBook.id]);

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

  const switchBook = useCallback(
    (bookId: string) => {
      const target = books.find((b) => b.id === bookId);
      if (!target || target.id === activeBook.id) return;
      ngkosService.switchBookStorage(target.storageKey);
      setActiveBookId(target.id);
      setDataVersion((v) => v + 1);
    },
    [books, activeBook.id]
  );

  const createBook = useCallback((input: CreateBookInput): Book => {
    const name = input.name.trim();
    if (!name) {
      throw new Error("Nama buku wajib diisi.");
    }
    const id = `book-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`;
    const color: BookColor = input.color ?? "blue";
    const newBook: Book = {
      id,
      name,
      slug: input.slug?.trim() || slugifyBookName(name),
      color,
      storageKey: `${STORAGE_KEY}.${id}`,
      created_at: getNowTimestamp(),
    };
    setBooks((prev) => [...prev, newBook]);
    ngkosService.switchBookStorage(newBook.storageKey);
    setActiveBookId(newBook.id);
    setDataVersion((v) => v + 1);
    return newBook;
  }, []);

  const updateBook = useCallback((bookId: string, input: UpdateBookInput) => {
    setBooks((prev) =>
      prev.map((book) => {
        if (book.id !== bookId) return book;
        const nextName =
          input.name !== undefined ? input.name.trim() || book.name : book.name;
        const nextSlug =
          input.slug !== undefined
            ? input.slug.trim() || slugifyBookName(nextName)
            : book.slug;
        return {
          ...book,
          name: nextName,
          slug: nextSlug,
          color: input.color ?? book.color,
        };
      })
    );
  }, []);

  const deleteBook = useCallback(
    (bookId: string) => {
      if (books.length <= 1) {
        throw new Error("Minimal harus ada satu buku.");
      }
      const target = books.find((b) => b.id === bookId);
      if (!target) return;
      try {
        window.localStorage.removeItem(target.storageKey);
      } catch {
        // Ignore storage access errors
      }
      const remaining = books.filter((b) => b.id !== bookId);
      setBooks(remaining);
      if (activeBook.id === bookId && remaining[0]) {
        ngkosService.switchBookStorage(remaining[0].storageKey);
        setActiveBookId(remaining[0].id);
        setDataVersion((v) => v + 1);
      }
    },
    [books, activeBook.id]
  );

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
        books,
        activeBook,
        switchBook,
        createBook,
        updateBook,
        deleteBook,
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
