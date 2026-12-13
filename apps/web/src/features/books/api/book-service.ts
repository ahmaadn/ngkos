import { BOOKS_STORAGE_KEY, STORAGE_KEY } from "@/lib/constants";
import { getNowTimestamp } from "@/lib/format";
import { switchBookStorage } from "@/lib/storage/repository-provider";
import type {
  Book,
  BookColor,
  CreateBookInput,
  UpdateBookInput,
} from "@/lib/types";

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
   * Lists all available cashbooks and ensures at least the default book exists.
   */
  async listBooks(): Promise<Book[]> {
    return readBooksFromStorage();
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
    const books = readBooksFromStorage();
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
    const books = readBooksFromStorage();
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
    writeBooksToStorage([...books, newBook]);
    switchBookStorage(newBook.storageKey);
    return newBook;
  },

  /**
   * Updates metadata of an existing cashbook.
   */
  async updateBook(bookId: string, input: UpdateBookInput): Promise<Book> {
    const books = readBooksFromStorage();
    let updated: Book | null = null;
    const nextBooks = books.map((book) => {
      if (book.id !== bookId) return book;
      const nextName =
        input.name !== undefined ? input.name.trim() || book.name : book.name;
      const nextSlug =
        input.slug !== undefined
          ? input.slug.trim() || slugifyBookName(nextName)
          : book.slug;
      updated = {
        ...book,
        name: nextName,
        slug: nextSlug,
        color: input.color ?? book.color,
      };
      return updated;
    });

    if (!updated) {
      throw new Error("Buku tidak ditemukan.");
    }
    writeBooksToStorage(nextBooks);
    return updated;
  },

  /**
   * Deletes a cashbook and its local storage data, returning the next active book
   * if the deleted book was currently active.
   */
  async deleteBook(
    bookId: string,
    activeBookId: string
  ): Promise<{ nextActiveBook: Book | null }> {
    const books = readBooksFromStorage();
    if (books.length <= 1) {
      throw new Error("Minimal harus ada satu buku.");
    }
    const target = books.find((b) => b.id === bookId);
    if (!target) {
      throw new Error("Buku tidak ditemukan.");
    }

    try {
      window.localStorage.removeItem(target.storageKey);
    } catch {
      // Ignore storage access errors
    }

    const remaining = books.filter((b) => b.id !== bookId);
    writeBooksToStorage(remaining);

    if (activeBookId === bookId && remaining[0]) {
      switchBookStorage(remaining[0].storageKey);
      return { nextActiveBook: remaining[0] };
    }
    return { nextActiveBook: null };
  },
};
