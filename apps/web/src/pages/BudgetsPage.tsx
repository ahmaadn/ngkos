import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Alert,
  Button,
  Card,
  Chip,
  Description,
  Drawer,
  EmptyState,
  Input,
  Label,
  ProgressBar,
  Skeleton,
  Spinner,
  TextField,
  Tooltip,
} from "@heroui/react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { FormSelect } from "../components/FormSelect";
import {
  BUDGET_DANGER_PERCENT,
  BUDGET_WARNING_PERCENT,
} from "../config/constants";
import { useApp } from "../context/AppContext";
import { ngkosService } from "../services/ngkosService";
import type { BudgetStatus, Category } from "../types/schema";
import { formatRupiah, parseAmount, tryParseAmount } from "../utils/currency";
import { formatMonthLabel } from "../utils/date";

export function BudgetsPage() {
  const { activeMonth, dataVersion, notifyDataChanged, showToast } = useApp();

  const [budgets, setBudgets] = useState<BudgetStatus[]>([]);
  const [expenseCategories, setExpenseCategories] = useState<Category[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [selectedCategoryId, setSelectedCategoryId] = useState("");
  const [limitInput, setLimitInput] = useState("");
  const [formError, setFormError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const [deletingBudget, setDeletingBudget] = useState<BudgetStatus | null>(
    null
  );
  const [isDeleting, setIsDeleting] = useState(false);

  useEffect(() => {
    let active = true;
    setIsLoading(true);

    async function load() {
      const [statuses, cats] = await Promise.all([
        ngkosService.getBudgetStatuses(activeMonth),
        ngkosService.listCategories({ type: "expense", activeOnly: true }),
      ]);
      if (!active) return;
      setBudgets(statuses);
      setExpenseCategories(cats);
      setIsLoading(false);
    }

    void load();
    return () => {
      active = false;
    };
  }, [activeMonth, dataVersion]);

  const totals = useMemo(() => {
    let limit = 0;
    let spent = 0;
    for (const b of budgets) {
      limit += b.limit_amount;
      spent += b.spent_amount;
    }
    return { limit, spent, remaining: limit - spent };
  }, [budgets]);

  const limitPreview = useMemo(
    () => (limitInput.trim() ? tryParseAmount(limitInput) : null),
    [limitInput]
  );

  const categoryOptions = useMemo(
    () =>
      expenseCategories.map((cat) => ({
        id: String(cat.id),
        label: cat.name,
      })),
    [expenseCategories]
  );

  const openCreateModal = () => {
    const usedIds = new Set(budgets.map((b) => b.category_id));
    const firstAvailable =
      expenseCategories.find((c) => !usedIds.has(c.id)) ?? expenseCategories[0];
    setSelectedCategoryId(firstAvailable ? String(firstAvailable.id) : "");
    setLimitInput("");
    setFormError(null);
    setModalOpen(true);
  };

  const openEditModal = (item: BudgetStatus) => {
    setSelectedCategoryId(String(item.category_id));
    setLimitInput(String(item.limit_amount));
    setFormError(null);
    setModalOpen(true);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);

    try {
      const catId = Number.parseInt(selectedCategoryId, 10);
      if (!Number.isInteger(catId)) {
        throw new Error("Pilih kategori pengeluaran.");
      }
      const limitAmount = parseAmount(limitInput, {
        fieldLabel: "Batas anggaran",
      });

      setIsSubmitting(true);
      await ngkosService.upsertBudget({
        category_id: catId,
        month: activeMonth,
        limit_amount: limitAmount,
      });
      setModalOpen(false);
      notifyDataChanged();
      showToast("Anggaran berhasil disimpan.");
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Gagal menyimpan anggaran."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDelete = async () => {
    if (!deletingBudget) return;
    try {
      setIsDeleting(true);
      await ngkosService.deleteBudget(deletingBudget.budget_id);
      setDeletingBudget(null);
      notifyDataChanged();
      showToast("Anggaran dihapus.");
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal menghapus anggaran.",
        "danger"
      );
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted">
          Batas pengeluaran kategori untuk {formatMonthLabel(activeMonth)}
        </p>
        <Button variant="primary" size="sm" onPress={openCreateModal}>
          <Plus className="size-4" />
          <span>Atur Anggaran</span>
        </Button>
      </div>

      {/* Overview Strip */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <Card>
          <Card.Header className="pb-1">
            <Card.Description className="text-xs font-medium">
              Total Limit Anggaran
            </Card.Description>
          </Card.Header>
          <Card.Content className="pt-0">
            <div className="font-mono-num text-xl font-semibold text-foreground">
              {formatRupiah(totals.limit)}
            </div>
          </Card.Content>
        </Card>

        <Card>
          <Card.Header className="pb-1">
            <Card.Description className="text-xs font-medium">
              Total Terpakai
            </Card.Description>
          </Card.Header>
          <Card.Content className="pt-0">
            <div className="font-mono-num text-xl font-semibold text-danger">
              {formatRupiah(totals.spent)}
            </div>
          </Card.Content>
        </Card>

        <Card>
          <Card.Header className="pb-1">
            <Card.Description className="text-xs font-medium">
              Sisa Keseluruhan
            </Card.Description>
          </Card.Header>
          <Card.Content className="pt-0">
            <div
              className={`font-mono-num text-xl font-semibold ${
                totals.remaining < 0 ? "text-danger" : "text-success"
              }`}
            >
              {formatRupiah(totals.remaining)}
            </div>
          </Card.Content>
        </Card>
      </div>

      {/* Budget Cards */}
      {isLoading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <Skeleton className="h-32 rounded-3xl" />
          <Skeleton className="h-32 rounded-3xl" />
        </div>
      ) : budgets.length === 0 ? (
        <Card>
          <Card.Content>
            <EmptyState className="gap-3 py-10">
              <p className="text-sm font-medium text-foreground">
                Belum ada anggaran di {formatMonthLabel(activeMonth)}
              </p>
              <p className="max-w-md text-xs text-muted">
                Tetapkan batas pengeluaran per kategori agar arus kas bulanan
                lebih terkendali.
              </p>
              <Button variant="primary" size="sm" onPress={openCreateModal}>
                <Plus className="size-4" />
                <span>Buat Anggaran Pertama</span>
              </Button>
            </EmptyState>
          </Card.Content>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {budgets.map((item) => {
            const isDanger = item.usage_percent >= BUDGET_DANGER_PERCENT;
            const isWarning =
              !isDanger && item.usage_percent >= BUDGET_WARNING_PERCENT;
            const chipColor = isDanger
              ? "danger"
              : isWarning
                ? "warning"
                : "success";
            const chipLabel = isDanger
              ? "Melebihi Batas"
              : isWarning
                ? "Hampir Habis"
                : "Aman";

            return (
              <Card key={item.budget_id}>
                <Card.Header className="flex-row items-start justify-between gap-2 pb-2">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Card.Title>{item.category_name}</Card.Title>
                      <Chip size="sm" variant="soft" color={chipColor}>
                        <Chip.Label>{chipLabel}</Chip.Label>
                      </Chip>
                    </div>
                    <Card.Description className="font-mono-num mt-0.5 text-xs">
                      Terpakai {formatRupiah(item.spent_amount)} dari{" "}
                      {formatRupiah(item.limit_amount)}
                    </Card.Description>
                  </div>

                  <div className="flex items-center gap-1">
                    <Tooltip delay={300}>
                      <Tooltip.Trigger>
                        <Button
                          isIconOnly
                          size="sm"
                          variant="ghost"
                          aria-label="Edit anggaran"
                          onPress={() => openEditModal(item)}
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
                          aria-label="Hapus anggaran"
                          onPress={() => setDeletingBudget(item)}
                        >
                          <Trash2 className="size-3.5 text-danger" />
                        </Button>
                      </Tooltip.Trigger>
                      <Tooltip.Content>Hapus</Tooltip.Content>
                    </Tooltip>
                  </div>
                </Card.Header>

                <Card.Content className="gap-2 pt-0">
                  <ProgressBar
                    aria-label={`Progres anggaran ${item.category_name}`}
                    value={Math.min(100, item.usage_percent)}
                    color={chipColor}
                  >
                    <ProgressBar.Track>
                      <ProgressBar.Fill />
                    </ProgressBar.Track>
                  </ProgressBar>

                  <div className="flex items-center justify-between font-mono-num text-xs">
                    <span
                      className={
                        item.remaining_amount < 0
                          ? "text-danger"
                          : "text-muted"
                      }
                    >
                      {item.remaining_amount >= 0
                        ? `Sisa: ${formatRupiah(item.remaining_amount)}`
                        : `Over: ${formatRupiah(Math.abs(item.remaining_amount))}`}
                    </span>
                    <span className="font-semibold text-foreground">
                      {item.usage_percent.toFixed(1)}%
                    </span>
                  </div>
                </Card.Content>
              </Card>
            );
          })}
        </div>
      )}

      {/* Upsert Budget Sheet */}
      <Drawer.Backdrop
        isOpen={modalOpen}
        onOpenChange={setModalOpen}
        variant="blur"
        isDismissable={!isSubmitting}
      >
        <Drawer.Content placement="right">
          <Drawer.Dialog>
            <Drawer.CloseTrigger />
            <Drawer.Header>
              <Drawer.Heading>
                Atur Anggaran ({formatMonthLabel(activeMonth)})
              </Drawer.Heading>
            </Drawer.Header>

            <form onSubmit={handleSubmit} className="flex flex-1 flex-col">
              <Drawer.Body className="flex flex-1 flex-col gap-4 py-2">
                {formError && (
                  <Alert status="danger">
                    <Alert.Indicator />
                    <Alert.Content>
                      <Alert.Description>{formError}</Alert.Description>
                    </Alert.Content>
                  </Alert>
                )}

                <FormSelect
                  label="Kategori Pengeluaran"
                  placeholder="Pilih kategori"
                  value={selectedCategoryId}
                  onChange={setSelectedCategoryId}
                  options={categoryOptions}
                  variant="secondary"
                  isRequired
                />

                <TextField
                  fullWidth
                  isRequired
                  name="limitAmount"
                  value={limitInput}
                  onChange={setLimitInput}
                >
                  <Label>Batas Limit (Rp)</Label>
                  <Input
                    autoFocus
                    variant="secondary"
                    className="font-mono-num"
                    placeholder="cth: 800rb"
                  />
                  <Description className="font-mono-num">
                    {limitPreview !== null
                      ? `= ${formatRupiah(limitPreview)}`
                      : "cth: 500rb, 1,2jt"}
                  </Description>
                </TextField>
              </Drawer.Body>

              <Drawer.Footer>
                <Button
                  type="button"
                  variant="tertiary"
                  size="sm"
                  isDisabled={isSubmitting}
                  onPress={() => setModalOpen(false)}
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
                    "Simpan Anggaran"
                  )}
                </Button>
              </Drawer.Footer>
            </form>
          </Drawer.Dialog>
        </Drawer.Content>
      </Drawer.Backdrop>

      <ConfirmDialog
        isOpen={Boolean(deletingBudget)}
        onOpenChange={(open) => {
          if (!open) setDeletingBudget(null);
        }}
        title="Hapus Anggaran?"
        description={
          deletingBudget
            ? `Anggaran untuk kategori "${deletingBudget.category_name}" pada bulan ${formatMonthLabel(activeMonth)} akan dihapus.`
            : ""
        }
        confirmLabel="Hapus"
        isLoading={isDeleting}
        onConfirm={handleDelete}
      />
    </div>
  );
}
