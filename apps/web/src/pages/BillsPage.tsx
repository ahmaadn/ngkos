import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Alert,
  Button,
  Card,
  Chip,
  Description,
  EmptyState,
  Input,
  Label,
  Modal,
  Skeleton,
  Spinner,
  Switch,
  TextField,
  Tooltip,
} from "@heroui/react";
import { CheckCircle2, Pencil, Plus, Trash2 } from "lucide-react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { FormSelect } from "../components/FormSelect";
import { PayBillModal } from "../components/PayBillModal";
import { useApp } from "../context/AppContext";
import { ngkosService } from "../services/ngkosService";
import type {
  Account,
  Category,
  RecurringBill,
  RecurringBillStatus,
} from "../types/schema";
import { formatRupiah, parseAmount, tryParseAmount } from "../utils/currency";
import { formatDateId, formatMonthLabel } from "../utils/date";

export function BillsPage() {
  const { activeMonth, dataVersion, notifyDataChanged, showToast } = useApp();

  const [billStatuses, setBillStatuses] = useState<RecurringBillStatus[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const [payingBill, setPayingBill] = useState<RecurringBillStatus | null>(
    null
  );
  const [formOpen, setFormOpen] = useState(false);
  const [editingBill, setEditingBill] = useState<RecurringBill | null>(null);
  const [deletingBill, setDeletingBill] = useState<RecurringBill | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  // Bill Form State
  const [name, setName] = useState("");
  const [amountInput, setAmountInput] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [defaultAccountId, setDefaultAccountId] = useState("");
  const [dueDay, setDueDay] = useState("1");
  const [formError, setFormError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    let active = true;
    setIsLoading(true);

    async function load() {
      const [statuses, cats, accs] = await Promise.all([
        ngkosService.getRecurringBillStatuses(activeMonth, {
          activeOnly: false,
        }),
        ngkosService.listCategories({ type: "expense", activeOnly: false }),
        ngkosService.listAccounts({ activeOnly: false }),
      ]);
      if (!active) return;
      setBillStatuses(statuses);
      setCategories(cats);
      setAccounts(accs);
      setIsLoading(false);
    }

    void load();
    return () => {
      active = false;
    };
  }, [activeMonth, dataVersion]);

  const categoryOptions = useMemo(
    () =>
      categories
        .filter((c) => c.is_active || String(c.id) === categoryId)
        .map((cat) => ({ id: String(cat.id), label: cat.name })),
    [categories, categoryId]
  );

  const accountOptions = useMemo(
    () => [
      { id: "__none__", label: "Tidak Ditentukan" },
      ...accounts
        .filter((a) => a.is_active || String(a.id) === defaultAccountId)
        .map((acc) => ({ id: String(acc.id), label: acc.name })),
    ],
    [accounts, defaultAccountId]
  );

  const openCreateForm = () => {
    const firstCat = categories.find((c) => c.is_active) ?? categories[0];
    setEditingBill(null);
    setName("");
    setAmountInput("");
    setCategoryId(firstCat ? String(firstCat.id) : "");
    setDefaultAccountId("");
    setDueDay("5");
    setFormError(null);
    setFormOpen(true);
  };

  const openEditForm = (bill: RecurringBill) => {
    setEditingBill(bill);
    setName(bill.name);
    setAmountInput(String(bill.amount));
    setCategoryId(String(bill.category_id));
    setDefaultAccountId(
      bill.default_account_id !== null ? String(bill.default_account_id) : ""
    );
    setDueDay(String(bill.due_day));
    setFormError(null);
    setFormOpen(true);
  };

  const handleToggleActive = async (bill: RecurringBill, next: boolean) => {
    try {
      await ngkosService.updateRecurringBill(bill.id, { is_active: next });
      notifyDataChanged();
      showToast(
        next
          ? `Tagihan "${bill.name}" diaktifkan.`
          : `Tagihan "${bill.name}" dinonaktifkan.`
      );
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal mengubah status tagihan.",
        "danger"
      );
    }
  };

  const handleSubmitForm = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);

    try {
      const trimmedName = name.trim();
      if (!trimmedName) {
        throw new Error("Nama tagihan wajib diisi.");
      }
      const amount = parseAmount(amountInput, {
        fieldLabel: "Nominal tagihan",
      });
      const parsedCatId = Number.parseInt(categoryId, 10);
      if (!Number.isInteger(parsedCatId)) {
        throw new Error("Pilih kategori pengeluaran.");
      }
      const parsedDueDay = Number.parseInt(dueDay, 10);
      if (
        !Number.isInteger(parsedDueDay) ||
        parsedDueDay < 1 ||
        parsedDueDay > 31
      ) {
        throw new Error("Tanggal jatuh tempo harus antara 1 dan 31.");
      }
      const resolvedDefaultAcc = defaultAccountId
        ? Number.parseInt(defaultAccountId, 10)
        : null;

      setIsSubmitting(true);
      if (editingBill) {
        await ngkosService.updateRecurringBill(editingBill.id, {
          name: trimmedName,
          amount,
          category_id: parsedCatId,
          default_account_id: resolvedDefaultAcc,
          due_day: parsedDueDay,
        });
      } else {
        await ngkosService.createRecurringBill({
          name: trimmedName,
          amount,
          category_id: parsedCatId,
          default_account_id: resolvedDefaultAcc,
          due_day: parsedDueDay,
        });
      }
      setFormOpen(false);
      notifyDataChanged();
      showToast(
        editingBill
          ? "Tagihan rutin berhasil diperbarui."
          : "Tagihan rutin berhasil ditambahkan."
      );
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Gagal menyimpan tagihan."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDeleteConfirm = async () => {
    if (!deletingBill) return;
    try {
      setIsDeleting(true);
      await ngkosService.deleteRecurringBill(deletingBill.id);
      setDeletingBill(null);
      notifyDataChanged();
      showToast("Template tagihan dihapus.");
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal menghapus tagihan.",
        "danger"
      );
    } finally {
      setIsDeleting(false);
    }
  };

  const amountPreview = amountInput.trim() ? tryParseAmount(amountInput) : null;

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted">
          Status pembayaran tagihan rutin untuk {formatMonthLabel(activeMonth)}
        </p>
        <Button variant="primary" size="sm" onPress={openCreateForm}>
          <Plus className="size-4" />
          <span>Tambah Tagihan</span>
        </Button>
      </div>

      {isLoading ? (
        <div className="flex flex-col gap-3">
          <Skeleton className="h-20 rounded-3xl" />
          <Skeleton className="h-20 rounded-3xl" />
        </div>
      ) : billStatuses.length === 0 ? (
        <Card>
          <Card.Content>
            <EmptyState className="gap-3 py-10">
              <p className="text-sm font-medium text-foreground">
                Belum ada tagihan rutin terdaftar
              </p>
              <p className="max-w-md text-xs text-muted">
                Simpan tagihan bulanan seperti Sewa Kos, WiFi, atau Listrik agar
                mudah dipantau dan dibayar setiap bulan.
              </p>
              <Button variant="primary" size="sm" onPress={openCreateForm}>
                <Plus className="size-4" />
                <span>Tambah Tagihan Pertama</span>
              </Button>
            </EmptyState>
          </Card.Content>
        </Card>
      ) : (
        <div className="flex flex-col gap-3">
          {billStatuses.map((item) => {
            const { bill } = item;
            return (
              <Card
                key={bill.id}
                className={!bill.is_active ? "opacity-65" : undefined}
              >
                <Card.Content className="flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
                  <div className="flex min-w-0 flex-col gap-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-semibold text-foreground">
                        {bill.name}
                      </span>
                      {bill.is_active ? (
                        <Chip
                          size="sm"
                          variant="soft"
                          color={item.is_paid ? "success" : "warning"}
                        >
                          <Chip.Label>
                            {item.is_paid ? "Lunas" : "Belum Bayar"}
                          </Chip.Label>
                        </Chip>
                      ) : (
                        <Chip size="sm" variant="soft" color="default">
                          <Chip.Label>Nonaktif</Chip.Label>
                        </Chip>
                      )}
                      <Chip size="sm" variant="secondary">
                        <Chip.Label className="font-mono-num">
                          Tgl {bill.due_day}
                        </Chip.Label>
                      </Chip>
                    </div>

                    <div className="text-xs text-muted">
                      {item.category_name}
                      {item.default_account_name
                        ? ` · Akun default: ${item.default_account_name}`
                        : ""}
                      {item.is_paid && item.paid_date
                        ? ` · Terbayar ${formatRupiah(item.paid_amount)} (${formatDateId(item.paid_date)})`
                        : ""}
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center justify-between gap-3 sm:justify-end">
                    <span className="font-mono-num text-base font-semibold text-foreground">
                      {formatRupiah(bill.amount)}
                    </span>

                    <div className="flex items-center gap-2">
                      {bill.is_active &&
                        (item.is_paid ? (
                          <span className="inline-flex items-center gap-1 text-xs font-medium text-success">
                            <CheckCircle2 className="size-4" />
                            <span>Lunas</span>
                          </span>
                        ) : (
                          <Button
                            variant="primary"
                            size="sm"
                            onPress={() => setPayingBill(item)}
                          >
                            Bayar Tagihan
                          </Button>
                        ))}

                      <Switch
                        size="sm"
                        isSelected={bill.is_active}
                        onChange={(val) => handleToggleActive(bill, val)}
                        aria-label={`Aktifkan ${bill.name}`}
                      >
                        <Switch.Control>
                          <Switch.Thumb />
                        </Switch.Control>
                      </Switch>

                      <Tooltip delay={300}>
                        <Tooltip.Trigger>
                          <Button
                            isIconOnly
                            size="sm"
                            variant="ghost"
                            aria-label="Edit tagihan"
                            onPress={() => openEditForm(bill)}
                          >
                            <Pencil className="size-3.5" />
                          </Button>
                        </Tooltip.Trigger>
                        <Tooltip.Content>Edit</Tooltip.Content>
                      </Tooltip>

                      <Tooltip delay={300}>
                        <Tooltip.Trigger>
                          <Button
                            isIconOnly
                            size="sm"
                            variant="ghost"
                            aria-label="Hapus tagihan"
                            onPress={() => setDeletingBill(bill)}
                          >
                            <Trash2 className="size-3.5 text-danger" />
                          </Button>
                        </Tooltip.Trigger>
                        <Tooltip.Content>Hapus</Tooltip.Content>
                      </Tooltip>
                    </div>
                  </div>
                </Card.Content>
              </Card>
            );
          })}
        </div>
      )}

      <PayBillModal
        isOpen={Boolean(payingBill)}
        onOpenChange={(open) => {
          if (!open) setPayingBill(null);
        }}
        billStatus={payingBill}
        onPaid={() => {
          notifyDataChanged();
          showToast("Pembayaran tagihan berhasil dicatat.");
        }}
      />

      {/* Add / Edit Recurring Bill Modal */}
      <Modal.Backdrop
        isOpen={formOpen}
        onOpenChange={setFormOpen}
        variant="blur"
        isDismissable={!isSubmitting}
      >
        <Modal.Container size="md" placement="center">
          <Modal.Dialog>
            <Modal.CloseTrigger />
            <Modal.Header>
              <Modal.Heading>
                {editingBill ? "Edit Tagihan Rutin" : "Tambah Tagihan Rutin"}
              </Modal.Heading>
            </Modal.Header>

            <form onSubmit={handleSubmitForm}>
              <Modal.Body className="flex flex-col gap-4">
                {formError && (
                  <Alert status="danger">
                    <Alert.Indicator />
                    <Alert.Content>
                      <Alert.Description>{formError}</Alert.Description>
                    </Alert.Content>
                  </Alert>
                )}

                <TextField
                  fullWidth
                  isRequired
                  name="billName"
                  value={name}
                  onChange={setName}
                >
                  <Label>Nama Tagihan</Label>
                  <Input
                    autoFocus
                    placeholder="cth: Sewa Kos, Internet WiFi"
                  />
                </TextField>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <TextField
                    fullWidth
                    isRequired
                    name="billAmount"
                    value={amountInput}
                    onChange={setAmountInput}
                  >
                    <Label>Nominal (Rp)</Label>
                    <Input className="font-mono-num" placeholder="cth: 850rb" />
                    {amountPreview !== null && (
                      <Description className="font-mono-num">
                        = {formatRupiah(amountPreview)}
                      </Description>
                    )}
                  </TextField>

                  <TextField
                    fullWidth
                    isRequired
                    name="dueDay"
                    type="number"
                    value={dueDay}
                    onChange={setDueDay}
                  >
                    <Label>Jatuh Tempo (Tgl 1–31)</Label>
                    <Input className="font-mono-num" min={1} max={31} />
                  </TextField>
                </div>

                <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                  <FormSelect
                    label="Kategori Pengeluaran"
                    placeholder="Pilih kategori"
                    value={categoryId}
                    onChange={setCategoryId}
                    options={categoryOptions}
                    isRequired
                  />

                  <FormSelect
                    label="Akun Default (Opsional)"
                    value={defaultAccountId || "__none__"}
                    onChange={(val) =>
                      setDefaultAccountId(val === "__none__" ? "" : val)
                    }
                    options={accountOptions}
                  />
                </div>
              </Modal.Body>

              <Modal.Footer className="mt-4">
                <Button
                  type="button"
                  variant="tertiary"
                  size="sm"
                  isDisabled={isSubmitting}
                  onPress={() => setFormOpen(false)}
                >
                  Batal
                </Button>
                <Button
                  type="submit"
                  variant="primary"
                  size="sm"
                  isDisabled={isSubmitting}
                >
                  {isSubmitting ? (
                    <>
                      <Spinner color="current" size="sm" />
                      <span>Menyimpan...</span>
                    </>
                  ) : (
                    "Simpan Tagihan"
                  )}
                </Button>
              </Modal.Footer>
            </form>
          </Modal.Dialog>
        </Modal.Container>
      </Modal.Backdrop>

      <ConfirmDialog
        isOpen={Boolean(deletingBill)}
        onOpenChange={(open) => {
          if (!open) setDeletingBill(null);
        }}
        title="Hapus Tagihan Rutin?"
        description={
          deletingBill
            ? `Template tagihan "${deletingBill.name}" akan dihapus. Transaksi pembayaran yang sudah tercatat sebelumnya tetap tersimpan.`
            : ""
        }
        confirmLabel="Hapus"
        isLoading={isDeleting}
        onConfirm={handleDeleteConfirm}
      />
    </div>
  );
}
