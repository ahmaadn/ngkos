import { useMemo, useState, type FormEvent } from "react";
import { Button, Chip, InputGroup, Spinner } from "@heroui/react";
import { ArrowLeft, LogOut, Plus, Search } from "lucide-react";
import {
  useBooks,
  useCreateBook,
  useSwitchBook,
} from "@/features/books/api/use-books";
import { BookFormFields } from "@/features/books/components/book-form-fields";
import { BookItemButton } from "@/features/books/components/book-item-button";
import { showToast } from "@/lib/toast";
import type { BookColor } from "@/lib/types";
import { cn } from "@/lib/utils";

export interface SelectBooksPanelProps {
  view: "select" | "create";
  userEmail?: string | null;
  onBookSelected: () => void;
  onOpenCreate: () => void;
  onBackToSelect: () => void;
  onLogout: () => void;
}

export function SelectBooksPanel({
  view,
  userEmail,
  onBookSelected,
  onOpenCreate,
  onBackToSelect,
  onLogout,
}: SelectBooksPanelProps) {
  const { books, activeBook } = useBooks();
  const switchBookMutation = useSwitchBook();
  const createBookMutation = useCreateBook();

  const [searchQuery, setSearchQuery] = useState("");
  const [nameInput, setNameInput] = useState("");
  const [slugInput, setSlugInput] = useState("");
  const [colorInput, setColorInput] = useState<BookColor>("blue");

  const filteredBooks = useMemo(() => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return books;
    return books.filter(
      (book) =>
        book.name.toLowerCase().includes(query) ||
        book.slug.toLowerCase().includes(query)
    );
  }, [books, searchQuery]);

  const handleSelectBook = async (bookId: string) => {
    try {
      await switchBookMutation.mutateAsync(bookId);
      onBookSelected();
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal memilih buku.",
        "danger"
      );
    }
  };

  const handleOpenCreate = () => {
    setNameInput("");
    setSlugInput("");
    setColorInput("blue");
    onOpenCreate();
  };

  const handleCreateSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmedName = nameInput.trim();
    if (!trimmedName) {
      showToast("Nama buku wajib diisi.", "danger");
      return;
    }

    try {
      const created = await createBookMutation.mutateAsync({
        name: trimmedName,
        slug: slugInput.trim() || undefined,
        color: colorInput,
      });
      showToast(`Buku "${created.name}" dibuat.`);
      onBookSelected();
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal membuat buku.",
        "danger"
      );
    }
  };

  return (
    <div className="-mx-1 overflow-hidden px-1">
      <div
        className={cn(
          "flex w-[200%] items-center transition-transform duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none",
          view === "create" ? "-translate-x-1/2" : "translate-x-0"
        )}
      >
        <div
          className="w-1/2 shrink-0 px-1"
          aria-hidden={view !== "select"}
          inert={view !== "select"}
        >
          <div className="mb-5">
            <h1 className="text-xl font-bold tracking-tight text-foreground">
              Pilih buku
            </h1>
            <p className="mt-0.5 text-xs text-muted sm:text-[13px]">
              Data transaksi, akun, dan anggaran tersimpan terpisah per buku.
            </p>
          </div>

          <div className="space-y-3">
            <InputGroup variant="secondary" className="w-full">
              <InputGroup.Prefix>
                <Search className="size-4 text-muted" />
              </InputGroup.Prefix>
              <InputGroup.Input
                aria-label="Cari buku"
                placeholder="Cari buku..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
              />
            </InputGroup>

            <div className="max-h-72 space-y-2 overflow-y-auto pr-0.5">
              {filteredBooks.length > 0 ? (
                filteredBooks.map((book) => {
                  const isActive = book.id === activeBook?.id;
                  return (
                    <BookItemButton
                      key={book.id}
                      book={book}
                      variant="card"
                      isDisabled={switchBookMutation.isPending}
                      onClick={() => handleSelectBook(book.id)}
                      badge={
                        isActive ? (
                          <Chip size="sm" color="warning" variant="soft">
                            Default
                          </Chip>
                        ) : undefined
                      }
                    />
                  );
                })
              ) : (
                <div className="flex min-h-16 items-center justify-center rounded-2xl border border-dashed border-border/80 px-4 py-3 text-center text-xs text-muted">
                  <span className="truncate">
                    Tidak ada buku yang cocok dengan &ldquo;
                    {searchQuery.trim()}&rdquo;.
                  </span>
                </div>
              )}
            </div>

            <Button
              type="button"
              variant="secondary"
              fullWidth
              onPress={handleOpenCreate}
              className="font-semibold"
            >
              <Plus className="size-4" />
              <span>Buat buku baru</span>
            </Button>
          </div>

          <div className="mt-6">
            <button
              type="button"
              onClick={onLogout}
              className="inline-flex items-center gap-2 text-xs font-medium text-muted transition-colors hover:text-foreground"
            >
              <LogOut className="size-3.5" />
              <span>{userEmail ? `Keluar (${userEmail})` : "Keluar"}</span>
            </button>
          </div>
        </div>

        <div
          className="w-1/2 shrink-0 px-1"
          aria-hidden={view !== "create"}
          inert={view !== "create"}
        >
          <button
            type="button"
            onClick={onBackToSelect}
            className="mb-4 inline-flex items-center gap-1.5 text-xs font-medium text-muted transition-colors hover:text-foreground"
          >
            <ArrowLeft className="size-3.5" />
            <span>Kembali</span>
          </button>

          <div className="mb-5">
            <h1 className="text-xl font-bold tracking-tight text-foreground">
              Buat buku baru
            </h1>
            <p className="mt-0.5 text-xs text-muted sm:text-[13px]">
              Pisahkan pencatatan keuangan untuk kebutuhan yang berbeda.
            </p>
          </div>

          <form onSubmit={handleCreateSubmit} className="space-y-4">
            <BookFormFields
              name={nameInput}
              onNameChange={setNameInput}
              slug={slugInput}
              onSlugChange={setSlugInput}
              color={colorInput}
              onColorChange={setColorInput}
            />

            <Button
              type="submit"
              variant="primary"
              fullWidth
              isDisabled={createBookMutation.isPending}
              className="mt-1 font-semibold"
            >
              {createBookMutation.isPending ? (
                <Spinner size="sm" color="current" />
              ) : (
                <Plus className="size-4" />
              )}
              <span>
                {createBookMutation.isPending ? "Membuat..." : "Buat Buku"}
              </span>
            </Button>
          </form>
        </div>
      </div>
    </div>
  );
}
