import { useState, type FormEvent } from "react";
import {
  Button,
  Dropdown,
  Header,
  Input,
  Label,
  Modal,
  Separator,
  TextField,
} from "@heroui/react";
import {
  BookCopy,
  Check,
  ChevronsUpDown,
  Pencil,
  Plus,
  Trash2,
} from "lucide-react";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import {
  useBooks,
  useCreateBook,
  useDeleteBook,
  useSwitchBook,
  useUpdateBook,
} from "@/features/books/api/use-books";
import { BOOK_COLOR_STYLES } from "@/lib/constants";
import { showToast } from "@/lib/toast";
import type { Book, BookColor } from "@/lib/types";

const BOOK_COLOR_OPTIONS = Object.entries(BOOK_COLOR_STYLES) as [
  BookColor,
  { label: string; badgeClass: string },
][];

function getBookInitials(name: string): string {
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (words.length >= 2) {
    return (words[0][0] + words[1][0]).toUpperCase();
  }
  const single = words[0] ?? "BK";
  return single.slice(0, 2).toUpperCase();
}

interface BookSwitcherProps {
  onBookSelected?: () => void;
}

export function BookSwitcher({ onBookSelected }: BookSwitcherProps) {
  const { books, activeBook } = useBooks();
  const switchBookMutation = useSwitchBook();
  const createBookMutation = useCreateBook();
  const updateBookMutation = useUpdateBook();
  const deleteBookMutation = useDeleteBook();

  const [formOpen, setFormOpen] = useState(false);
  const [manageOpen, setManageOpen] = useState(false);
  const [editingBook, setEditingBook] = useState<Book | null>(null);
  const [deletingBook, setDeletingBook] = useState<Book | null>(null);

  const [nameInput, setNameInput] = useState("");
  const [slugInput, setSlugInput] = useState("");
  const [colorInput, setColorInput] = useState<BookColor>("blue");

  const activeColorStyle = activeBook
    ? (BOOK_COLOR_STYLES[activeBook.color] ?? BOOK_COLOR_STYLES.blue)
    : BOOK_COLOR_STYLES.blue;

  const openCreateModal = () => {
    setEditingBook(null);
    setNameInput("");
    setSlugInput("");
    setColorInput("blue");
    setFormOpen(true);
  };

  const openEditModal = (book: Book) => {
    setEditingBook(book);
    setNameInput(book.name);
    setSlugInput(book.slug);
    setColorInput(book.color ?? "blue");
    setFormOpen(true);
  };

  const handleMenuAction = (key: string | number) => {
    const id = String(key);
    if (id === "__new__") {
      openCreateModal();
      return;
    }
    if (id === "__manage__") {
      setManageOpen(true);
      return;
    }
    if (id !== activeBook?.id) {
      void switchBookMutation.mutateAsync(id).then((target) => {
        showToast(`Beralih ke buku "${target.name}".`);
      });
    }
    onBookSelected?.();
  };

  const handleFormSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmedName = nameInput.trim();
    if (!trimmedName) {
      showToast("Nama buku wajib diisi.", "danger");
      return;
    }

    try {
      if (editingBook) {
        await updateBookMutation.mutateAsync({
          bookId: editingBook.id,
          input: {
            name: trimmedName,
            slug: slugInput.trim() || undefined,
            color: colorInput,
          },
        });
        showToast(`Buku "${trimmedName}" diperbarui.`);
      } else {
        const created = await createBookMutation.mutateAsync({
          name: trimmedName,
          slug: slugInput.trim() || undefined,
          color: colorInput,
        });
        showToast(`Buku "${created.name}" dibuat.`);
        onBookSelected?.();
      }
      setFormOpen(false);
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal menyimpan buku.",
        "danger"
      );
    }
  };

  const handleConfirmDelete = async () => {
    if (!deletingBook) return;
    try {
      const removedName = deletingBook.name;
      await deleteBookMutation.mutateAsync(deletingBook.id);
      showToast(`Buku "${removedName}" dihapus.`);
      setDeletingBook(null);
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal menghapus buku.",
        "danger"
      );
    }
  };

  if (!activeBook) return null;

  return (
    <>
      <Dropdown>
        <Button
          variant="ghost"
          aria-label={`Pilih buku aktif: ${activeBook.name}`}
          className="h-auto w-full justify-start gap-2.5 rounded-xl px-2.5 py-2 text-left hover:bg-default/60 data-[pressed=true]:bg-default/70"
        >
          <span
            className={`flex size-8 shrink-0 items-center justify-center rounded-lg font-mono-num text-xs font-bold ${activeColorStyle.badgeClass}`}
          >
            {getBookInitials(activeBook.name)}
          </span>
          <span className="min-w-0 flex-1">
            <span className="block truncate text-sm font-semibold leading-tight text-foreground">
              {activeBook.name}
            </span>
            <span className="block truncate text-xs leading-tight text-muted">
              {activeBook.slug}
            </span>
          </span>
          <ChevronsUpDown className="size-4 shrink-0 text-muted" />
        </Button>

        <Dropdown.Popover placement="bottom start" className="min-w-56">
          <Dropdown.Menu onAction={handleMenuAction}>
            <Dropdown.Section>
              <Header>Buku</Header>
              {books.map((book) => {
                const isSelected = book.id === activeBook.id;
                const colorStyle =
                  BOOK_COLOR_STYLES[book.color] ?? BOOK_COLOR_STYLES.blue;
                return (
                  <Dropdown.Item
                    key={book.id}
                    id={book.id}
                    textValue={book.name}
                  >
                    <span
                      className={`flex size-5 shrink-0 items-center justify-center rounded-md font-mono-num text-[10px] font-bold ${colorStyle.badgeClass}`}
                    >
                      {getBookInitials(book.name)}
                    </span>
                    <Label className="truncate">{book.name}</Label>
                    {isSelected && (
                      <Check className="ms-auto size-4 shrink-0 text-foreground" />
                    )}
                  </Dropdown.Item>
                );
              })}
            </Dropdown.Section>

            <Separator />

            <Dropdown.Item id="__manage__" textValue="Semua buku">
              <BookCopy className="size-4 shrink-0 text-muted" />
              <Label>Semua buku</Label>
            </Dropdown.Item>
            <Dropdown.Item id="__new__" textValue="Buku baru">
              <Plus className="size-4 shrink-0 text-muted" />
              <Label>Buku baru</Label>
            </Dropdown.Item>
          </Dropdown.Menu>
        </Dropdown.Popover>
      </Dropdown>

      {/* Create / Edit Book Modal */}
      <Modal.Backdrop isOpen={formOpen} onOpenChange={setFormOpen} variant="blur">
        <Modal.Container size="sm" placement="center">
          <Modal.Dialog>
            <Modal.CloseTrigger />
            <Modal.Header>
              <Modal.Heading>
                {editingBook ? "Ubah Buku" : "Buku Baru"}
              </Modal.Heading>
            </Modal.Header>
            <form onSubmit={handleFormSubmit}>
              <Modal.Body className="flex flex-col gap-4 pt-1">
                <TextField
                  fullWidth
                  isRequired
                  name="bookName"
                  value={nameInput}
                  onChange={setNameInput}
                >
                  <Label>Nama Buku</Label>
                  <Input
                    variant="secondary"
                    placeholder="cth: Buku Kos, Tabungan, Usaha"
                    autoFocus
                  />
                </TextField>

                <TextField
                  fullWidth
                  name="bookSlug"
                  value={slugInput}
                  onChange={setSlugInput}
                >
                  <Label>Label / Subjudul (opsional)</Label>
                  <Input
                    variant="secondary"
                    placeholder="cth: pribadi, kos-2026"
                  />
                </TextField>

                <div className="flex flex-col gap-1.5">
                  <span className="text-xs font-medium text-foreground">
                    Warna Ikon
                  </span>
                  <div className="flex flex-wrap gap-2">
                    {BOOK_COLOR_OPTIONS.map(([colorKey, style]) => {
                      const active = colorInput === colorKey;
                      return (
                        <button
                          key={colorKey}
                          type="button"
                          onClick={() => setColorInput(colorKey)}
                          className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                            active
                              ? "border-foreground bg-default text-foreground"
                              : "border-separator bg-surface text-muted hover:text-foreground"
                          }`}
                        >
                          <span
                            className={`size-3 rounded-full ${style.badgeClass}`}
                          />
                          <span>{style.label}</span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              </Modal.Body>
              <Modal.Footer className="pt-4">
                <Button
                  type="button"
                  variant="tertiary"
                  size="sm"
                  onPress={() => setFormOpen(false)}
                >
                  Batal
                </Button>
                <Button type="submit" variant="primary" size="sm">
                  {editingBook ? "Simpan" : "Buat Buku"}
                </Button>
              </Modal.Footer>
            </form>
          </Modal.Dialog>
        </Modal.Container>
      </Modal.Backdrop>

      {/* Manage All Books Modal */}
      <Modal.Backdrop
        isOpen={manageOpen}
        onOpenChange={setManageOpen}
        variant="blur"
      >
        <Modal.Container size="md" placement="center" scroll="inside">
          <Modal.Dialog>
            <Modal.CloseTrigger />
            <Modal.Header>
              <Modal.Heading>Semua Buku</Modal.Heading>
            </Modal.Header>
            <Modal.Body className="flex flex-col gap-2 pt-1">
              {books.map((book) => {
                const isSelected = book.id === activeBook.id;
                const colorStyle =
                  BOOK_COLOR_STYLES[book.color] ?? BOOK_COLOR_STYLES.blue;
                return (
                  <div
                    key={book.id}
                    className={`flex items-center justify-between gap-3 rounded-xl border p-3 ${
                      isSelected
                        ? "border-accent/50 bg-default/40"
                        : "border-separator/70 bg-surface"
                    }`}
                  >
                    <button
                      type="button"
                      className="flex min-w-0 flex-1 items-center gap-2.5 text-left"
                      onClick={() => {
                        if (!isSelected) {
                          void switchBookMutation.mutateAsync(book.id).then(() => {
                            showToast(`Beralih ke buku "${book.name}".`);
                          });
                        }
                        setManageOpen(false);
                        onBookSelected?.();
                      }}
                    >
                      <span
                        className={`flex size-8 shrink-0 items-center justify-center rounded-lg font-mono-num text-xs font-bold ${colorStyle.badgeClass}`}
                      >
                        {getBookInitials(book.name)}
                      </span>
                      <span className="min-w-0 flex-1">
                        <span className="flex items-center gap-1.5">
                          <span className="truncate text-sm font-semibold text-foreground">
                            {book.name}
                          </span>
                          {isSelected && (
                            <span className="rounded-md bg-accent/15 px-1.5 py-0.5 text-[10px] font-medium text-accent">
                              Aktif
                            </span>
                          )}
                        </span>
                        <span className="block truncate text-xs text-muted">
                          {book.slug}
                        </span>
                      </span>
                    </button>

                    <div className="flex shrink-0 items-center gap-1">
                      <Button
                        isIconOnly
                        size="sm"
                        variant="ghost"
                        aria-label={`Ubah ${book.name}`}
                        onPress={() => openEditModal(book)}
                      >
                        <Pencil className="size-3.5" />
                      </Button>
                      <Button
                        isIconOnly
                        size="sm"
                        variant="ghost"
                        isDisabled={books.length <= 1}
                        aria-label={`Hapus ${book.name}`}
                        onPress={() => setDeletingBook(book)}
                      >
                        <Trash2 className="size-3.5 text-danger" />
                      </Button>
                    </div>
                  </div>
                );
              })}
            </Modal.Body>
            <Modal.Footer className="pt-4">
              <Button
                variant="tertiary"
                size="sm"
                onPress={() => setManageOpen(false)}
              >
                Tutup
              </Button>
              <Button
                variant="primary"
                size="sm"
                onPress={() => {
                  setManageOpen(false);
                  openCreateModal();
                }}
              >
                <Plus className="size-4" />
                <span>Buku baru</span>
              </Button>
            </Modal.Footer>
          </Modal.Dialog>
        </Modal.Container>
      </Modal.Backdrop>

      <ConfirmDialog
        isOpen={deletingBook !== null}
        onOpenChange={(open) => {
          if (!open) setDeletingBook(null);
        }}
        title="Hapus Buku?"
        description={
          deletingBook
            ? `Semua transaksi, akun, anggaran, dan rencana di dalam "${deletingBook.name}" akan dihapus permanen dari browser ini.`
            : ""
        }
        confirmLabel="Ya, Hapus"
        onConfirm={handleConfirmDelete}
      />
    </>
  );
}
