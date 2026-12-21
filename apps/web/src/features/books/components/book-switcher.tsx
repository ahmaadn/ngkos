import { useState } from "react";
import { Button, Dropdown, Header, Label, Modal, Separator } from "@heroui/react";
import { BookCopy, Check, Pencil, Plus, Trash2, BookBookmark as BookIcon } from "lucide-react";
import { ConfirmDialog } from "@/components/ui/confirm-dialog";
import {
  useBooks,
  useDeleteBook,
  useSwitchBook,
} from "@/features/books/api/use-books";
import { BookFormModal } from "@/features/books/components/book-form-modal";
import { BookItemButton } from "@/features/books/components/book-item-button";
import { getBookInitials } from "@/features/books/utils/book-helpers";
import { BOOK_COLOR_STYLES } from "@/lib/constants";
import { showToast } from "@/lib/toast";
import type { Book } from "@/lib/types";

interface BookSwitcherProps {
  onBookSelected?: () => void;
  collapsed?: boolean;
}

export function BookSwitcher({
  onBookSelected,
  collapsed = false,
}: BookSwitcherProps) {
  const { books, activeBook } = useBooks();
  const switchBookMutation = useSwitchBook();
  const deleteBookMutation = useDeleteBook();

  const [formOpen, setFormOpen] = useState(false);
  const [manageOpen, setManageOpen] = useState(false);
  const [editingBook, setEditingBook] = useState<Book | null>(null);
  const [deletingBook, setDeletingBook] = useState<Book | null>(null);

  const openCreateModal = () => {
    setEditingBook(null);
    setFormOpen(true);
  };

  const openEditModal = (book: Book) => {
    setEditingBook(book);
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
        <BookItemButton
          book={activeBook}
          variant="switcher"
          collapsed={collapsed}
        />

        <Dropdown.Popover placement="bottom start" className="min-w-56 rounded-3xl">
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
                    {/* <span
                      className={`flex size-5 shrink-0 items-center justify-center rounded-md font-mono-num text-[10px] font-bold ${colorStyle.badgeClass}`}
                    >
                      {getBookInitials(book.name)}
                    </span> */}
                    <BookIcon className="size-4" />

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

      <BookFormModal
        isOpen={formOpen}
        onOpenChange={setFormOpen}
        editingBook={editingBook}
        onCreated={() => onBookSelected?.()}
      />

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
