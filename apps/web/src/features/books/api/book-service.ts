import { apiClient } from "@/lib/api/client";
import { BOOKS_STORAGE_KEY, STORAGE_KEY } from "@/lib/constants";
import { getNowTimestamp } from "@/lib/format";
import { switchBookStorage } from "@/lib/storage/repository-provider";
import type {
  Book,
  BookColor,
  CreateBookInput,
  UpdateBookInput,
} from "@/lib/types";

interface BackendBook {
  id: number | string;
  user_id: number | string;
  name: string;
  slug: string;
  color: string;
  description: string;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

interface BackendBookListResponse {
  items: BackendBook[];
}

const VALID_COLORS = new Set<BookColor>([
  "blue",
  "emerald",
  "violet",
  "amber",
  "rose",
]);

function normalizeColor(raw: string | undefined): BookColor {
  if (raw && VALID_COLORS.has(raw as BookColor)) {
    return raw as BookColor;
  }
  return "blue";
}

function mapBackendBook(b: BackendBook): Book {
  const id = String(b.id);
  return {
    id,
    name: b.name,
    slug: b.slug || slugifyBookName(b.name),
    color: normalizeColor(b.color),
    storageKey: `${STORAGE_KEY}.${id}`,
    created_at: b.created_at,
  };
}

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

function readBooksFromStorage(): Book[] {
  try {
    const raw = window.localStorage.getItem(BOOKS_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw) as unknown;
      if (Array.isArray(parsed) && parsed.length > 0) {
        const valid = parsed.filter(
          (item): item is Book =>
            typeof item === "object" &&
            item !== null &&
            typeof (item as Book).id === "string" &&
            typeof (item as Book).name === "string" &&
            typeof (item as Book).storageKey === "string"
        );
        if (valid.length > 0) return valid;
      }
    }
  } catch {
    // Ignore storage access or parse errors
  }

  const seed = [createDefaultBook()];
  writeBooksToStorage(seed);
  return seed;
}

function writeBooksToStorage(books: Book[]): void {
  try {
    window.localStorage.setItem(BOOKS_STORAGE_KEY, JSON.stringify(books));
  } catch {
    // Ignore storage access errors
  }
}

export const bookService = {
  /**
   * Lists all available cashbooks for the authenticated user.
   */
  async listBooks(): Promise<Book[]> {
    const res = await apiClient.get<BackendBookListResponse>("/books");
    const mapped = res.items.map(mapBackendBook);
    if (mapped.length > 0) {
      writeBooksToStorage(mapped);
    }
    return mapped;
  },

  /**
   * Resolves the active book from `activeBookId` (falling back to the first book)
   * and synchronizes the active repository storage key.
   */
  syncActiveBookStorage(activeBookId: string): Book {
    const books = readBooksFromStorage();
    const activeBook = books.find((b) => b.id === activeBookId) ?? books[0];
    switchBookStorage(activeBook.storageKey);
    return activeBook;
  },

  /**
   * Switches the active repository storage to the target book.
   */
  async switchBook(bookId: string): Promise<Book> {
    const books = await this.listBooks();
    const target = books.find((b) => b.id === bookId);
    if (!target) {
      throw new Error("Buku tidak ditemukan.");
    }
    switchBookStorage(target.storageKey);
    return target;
  },

  /**
   * Creates a new cashbook and switches storage to it.
   */
  async createBook(input: CreateBookInput): Promise<Book> {
    const name = input.name.trim();
    if (!name) {
      throw new Error("Nama buku wajib diisi.");
    }

    const created = await apiClient.post<BackendBook>("/books", {
      name,
      slug: input.slug?.trim() || undefined,
      color: input.color ?? "blue",
      description: "",
    });
    const mapped = mapBackendBook(created);
    const current = readBooksFromStorage();
    writeBooksToStorage([
      ...current.filter((b) => b.id !== mapped.id),
      mapped,
    ]);
    switchBookStorage(mapped.storageKey);
    return mapped;
  },

  /**
   * Updates metadata of an existing cashbook.
   */
  async updateBook(bookId: string, input: UpdateBookInput): Promise<Book> {
    const updated = await apiClient.patch<BackendBook>(`/books/${bookId}`, {
      name: input.name !== undefined ? input.name.trim() : undefined,
      slug: input.slug !== undefined ? input.slug.trim() : undefined,
      color: input.color,
    });
    const mapped = mapBackendBook(updated);
    const current = readBooksFromStorage();
    writeBooksToStorage(
      current.map((b) => (b.id === mapped.id ? mapped : b))
    );
    return mapped;
  },

  /**
   * Deletes a cashbook and its local storage data, returning the next active book
   * if the deleted book was currently active.
   */
  async deleteBook(
    bookId: string,
    activeBookId: string
  ): Promise<{ nextActiveBook: Book | null }> {
    await apiClient.delete<void>(`/books/${bookId}`);
    try {
      window.localStorage.removeItem(`${STORAGE_KEY}.${bookId}`);
    } catch {
      // Ignore storage errors
    }
    const remaining = await this.listBooks();
    if (activeBookId === bookId && remaining[0]) {
      switchBookStorage(remaining[0].storageKey);
      return { nextActiveBook: remaining[0] };
    }
    return { nextActiveBook: null };
  },
};
