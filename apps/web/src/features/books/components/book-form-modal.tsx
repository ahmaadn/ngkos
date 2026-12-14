import { useState, type FormEvent } from "react";
import { Button, Modal } from "@heroui/react";
import { useCreateBook, useUpdateBook } from "@/features/books/api/use-books";
import { BookFormFields } from "@/features/books/components/book-form-fields";
import { showToast } from "@/lib/toast";
import type { Book, BookColor } from "@/lib/types";

export interface BookFormModalProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  editingBook?: Book | null;
  onCreated?: (book: Book) => void;
}

export function BookFormModal({
  isOpen,
  onOpenChange,
  editingBook = null,
  onCreated,
}: BookFormModalProps) {
  const createBookMutation = useCreateBook();
  const updateBookMutation = useUpdateBook();

  const [nameInput, setNameInput] = useState(editingBook?.name ?? "");
  const [slugInput, setSlugInput] = useState(editingBook?.slug ?? "");
  const [colorInput, setColorInput] = useState<BookColor>(
    editingBook?.color ?? "blue"
  );

  // Sync form state when opening or switching editingBook
  const [prevKey, setPrevKey] = useState<string>("");
  const currentKey = `${isOpen}-${editingBook?.id ?? "new"}`;
  if (currentKey !== prevKey) {
    setPrevKey(currentKey);
    if (isOpen) {
      setNameInput(editingBook?.name ?? "");
      setSlugInput(editingBook?.slug ?? "");
      setColorInput(editingBook?.color ?? "blue");
    }
  }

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
        onCreated?.(created);
      }
      onOpenChange(false);
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal menyimpan buku.",
        "danger"
      );
    }
  };

  return (
    <Modal.Backdrop isOpen={isOpen} onOpenChange={onOpenChange} variant="blur">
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
              <BookFormFields
                name={nameInput}
                onNameChange={setNameInput}
                slug={slugInput}
                onSlugChange={setSlugInput}
                color={colorInput}
                onColorChange={setColorInput}
                autoFocus
              />
            </Modal.Body>
            <Modal.Footer className="pt-4">
              <Button
                type="button"
                variant="tertiary"
                size="sm"
                onPress={() => onOpenChange(false)}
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
  );
}
