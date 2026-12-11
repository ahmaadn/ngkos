import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Alert,
  Button,
  Description,
  Input,
  Label,
  Modal,
  Separator,
  Spinner,
  Surface,
  TextArea,
  TextField,
} from "@heroui/react";
import { Plus, Star, Trash2 } from "lucide-react";
import { ngkosService } from "../services/ngkosService";
import type {
  Account,
  Category,
  PlanDetail,
  PlanGroup,
  PlanLinkInput,
  PlanPriority,
} from "../types/schema";
import { formatRupiah, parseAmount, tryParseAmount } from "../utils/currency";
import { isValidIsoDate } from "../utils/date";
import { FormSelect } from "./FormSelect";

interface DraftLinkRow {
  localId: number;
  title: string;
  url: string;
  listedPriceInput: string;
  isPrimary: boolean;
}

interface PlanModalProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  plan?: PlanDetail | null;
  defaultGroupId?: number | null;
  onSaved: () => void;
}

const PRIORITY_OPTIONS = [
  { id: "high", label: "Tinggi" },
  { id: "medium", label: "Sedang" },
  { id: "low", label: "Rendah" },
] as const;

export function PlanModal({
  isOpen,
  onOpenChange,
  plan = null,
  defaultGroupId = null,
  onSaved,
}: PlanModalProps) {
  const isEditing = Boolean(plan);

  const [groups, setGroups] = useState<PlanGroup[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [accounts, setAccounts] = useState<Account[]>([]);

  const [name, setName] = useState("");
  const [groupId, setGroupId] = useState("");
  const [priority, setPriority] = useState<PlanPriority>("medium");
  const [quantity, setQuantity] = useState("1");
  const [minBudgetInput, setMinBudgetInput] = useState("0");
  const [maxBudgetInput, setMaxBudgetInput] = useState("");
  const [targetDate, setTargetDate] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [accountId, setAccountId] = useState("");
  const [note, setNote] = useState("");
  const [links, setLinks] = useState<DraftLinkRow[]>([]);

  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    let active = true;

    async function load() {
      const [allGroups, allCats, allAccs] = await Promise.all([
        ngkosService.listPlanGroups({ includeArchived: true }),
        ngkosService.listCategories({ type: "expense", activeOnly: false }),
        ngkosService.listAccounts({ activeOnly: false }),
      ]);
      if (!active) return;

      setGroups(allGroups);
      setCategories(allCats);
      setAccounts(allAccs);
      setError(null);

      if (plan) {
        setName(plan.name);
        setGroupId(plan.group_id !== null ? String(plan.group_id) : "");
        setPriority(plan.priority);
        setQuantity(String(plan.quantity));
        setMinBudgetInput(String(plan.min_budget));
        setMaxBudgetInput(
          plan.max_budget !== null ? String(plan.max_budget) : ""
        );
        setTargetDate(plan.target_date ?? "");
        setCategoryId(
          plan.category_id !== null ? String(plan.category_id) : ""
        );
        setAccountId(plan.account_id !== null ? String(plan.account_id) : "");
        setNote(plan.note);
        setLinks(
          plan.links.map((item, idx) => ({
            localId: idx + 1,
            title: item.title,
            url: item.url,
            listedPriceInput:
              item.listed_price !== null ? String(item.listed_price) : "",
            isPrimary: item.is_primary,
          }))
        );
      } else {
        const defaultGroup =
          (defaultGroupId !== null
            ? allGroups.find((g) => g.id === defaultGroupId)
            : undefined) ?? allGroups.find((g) => !g.is_archived);
        setName("");
        setGroupId(defaultGroup ? String(defaultGroup.id) : "");
        setPriority("medium");
        setQuantity("1");
        setMinBudgetInput("0");
        setMaxBudgetInput("");
        setTargetDate("");
        setCategoryId("");
        setAccountId("");
        setNote("");
        setLinks([]);
      }
    }

    void load();
    return () => {
      active = false;
    };
  }, [isOpen, plan, defaultGroupId]);

  const minPreview = useMemo(
    () =>
      minBudgetInput.trim()
        ? tryParseAmount(minBudgetInput, { allowZero: true })
        : null,
    [minBudgetInput]
  );

  const maxPreview = useMemo(
    () =>
      maxBudgetInput.trim()
        ? tryParseAmount(maxBudgetInput, { allowZero: true })
        : null,
    [maxBudgetInput]
  );

  const groupOptions = useMemo(
    () => [
      { id: "__none__", label: "Tanpa Grup" },
      ...groups.map((g) => ({
        id: String(g.id),
        label: `${g.name}${g.is_archived ? " (Arsip)" : ""}`,
      })),
    ],
    [groups]
  );

  const categoryOptions = useMemo(
    () => [
      { id: "__none__", label: "Opsional" },
      ...categories
        .filter((c) => c.is_active || c.id === plan?.category_id)
        .map((c) => ({ id: String(c.id), label: c.name })),
    ],
    [categories, plan?.category_id]
  );

  const accountOptions = useMemo(
    () => [
      { id: "__none__", label: "Opsional" },
      ...accounts
        .filter((a) => a.is_active || a.id === plan?.account_id)
        .map((a) => ({ id: String(a.id), label: a.name })),
    ],
    [accounts, plan?.account_id]
  );

  const addLinkRow = () => {
    setLinks((prev) => [
      ...prev,
      {
        localId: Date.now() + Math.floor(Math.random() * 1000),
        title: "",
        url: "",
        listedPriceInput: "",
        isPrimary: prev.length === 0,
      },
    ]);
  };

  const updateLinkRow = (
    localId: number,
    patch: Partial<Omit<DraftLinkRow, "localId">>
  ) => {
    setLinks((prev) =>
      prev.map((row) => (row.localId === localId ? { ...row, ...patch } : row))
    );
  };

  const setPrimaryLinkRow = (localId: number) => {
    setLinks((prev) =>
      prev.map((row) => ({ ...row, isPrimary: row.localId === localId }))
    );
  };

  const removeLinkRow = (localId: number) => {
    setLinks((prev) => {
      const remaining = prev.filter((row) => row.localId !== localId);
      if (
        remaining.length > 0 &&
        !remaining.some((row) => row.isPrimary)
      ) {
        remaining[0] = { ...remaining[0], isPrimary: true };
      }
      return remaining;
    });
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    try {
      const trimmedName = name.trim();
      if (!trimmedName) {
        throw new Error("Nama item rencana wajib diisi.");
      }

      const qty = Number.parseInt(quantity, 10);
      if (!Number.isInteger(qty) || qty < 1) {
        throw new Error("Kuantitas minimal 1.");
      }

      const minBudget = parseAmount(minBudgetInput.trim() || "0", {
        allowZero: true,
        fieldLabel: "Budget minimum",
      });

      let maxBudget: number | null = null;
      if (maxBudgetInput.trim()) {
        maxBudget = parseAmount(maxBudgetInput, {
          allowZero: true,
          fieldLabel: "Budget maksimum",
        });
        if (maxBudget < minBudget) {
          throw new Error("Budget maksimum harus >= budget minimum.");
        }
      }

      const cleanTargetDate = targetDate.trim() || null;
      if (cleanTargetDate && !isValidIsoDate(cleanTargetDate)) {
        throw new Error("Target tanggal tidak valid.");
      }

      const resolvedGroupId = groupId ? Number.parseInt(groupId, 10) : null;
      const resolvedCategoryId = categoryId
        ? Number.parseInt(categoryId, 10)
        : null;
      const resolvedAccountId = accountId
        ? Number.parseInt(accountId, 10)
        : null;

      const parsedLinks: PlanLinkInput[] = links.map((row, index) => {
        const trimmedUrl = row.url.trim();
        if (!trimmedUrl) {
          throw new Error(`URL pada link ke-${index + 1} wajib diisi.`);
        }
        const listedPrice = row.listedPriceInput.trim()
          ? parseAmount(row.listedPriceInput, {
              fieldLabel: `Harga link ke-${index + 1}`,
            })
          : null;
        return {
          title: row.title.trim(),
          url: trimmedUrl,
          listed_price: listedPrice,
          is_primary: row.isPrimary,
        };
      });

      setIsSubmitting(true);

      if (plan) {
        await ngkosService.updatePlan(plan.id, {
          group_id: resolvedGroupId,
          name: trimmedName,
          quantity: qty,
          min_budget: minBudget,
          max_budget: maxBudget,
          priority,
          category_id: resolvedCategoryId,
          account_id: resolvedAccountId,
          target_date: cleanTargetDate,
          note: note.trim(),
          links: parsedLinks,
        });
      } else {
        await ngkosService.createPlan({
          group_id: resolvedGroupId,
          name: trimmedName,
          quantity: qty,
          min_budget: minBudget,
          max_budget: maxBudget,
          priority,
          category_id: resolvedCategoryId,
          account_id: resolvedAccountId,
          target_date: cleanTargetDate,
          note: note.trim(),
          links: parsedLinks,
        });
      }

      onOpenChange(false);
      onSaved();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Gagal menyimpan rencana pembelian."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal.Backdrop
      isOpen={isOpen}
      onOpenChange={onOpenChange}
      variant="blur"
      isDismissable={!isSubmitting}
    >
      <Modal.Container size="lg" placement="center" scroll="inside">
        <Modal.Dialog>
          <Modal.CloseTrigger />
          <Modal.Header>
            <Modal.Heading>
              {isEditing
                ? "Edit Rencana Pembelian"
                : "Tambah Rencana Pembelian"}
            </Modal.Heading>
          </Modal.Header>

          <form onSubmit={handleSubmit}>
            <Modal.Body className="flex flex-col gap-4">
              {error && (
                <Alert status="danger">
                  <Alert.Indicator />
                  <Alert.Content>
                    <Alert.Description>{error}</Alert.Description>
                  </Alert.Content>
                </Alert>
              )}

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <TextField
                  fullWidth
                  isRequired
                  name="planName"
                  value={name}
                  onChange={setName}
                  className="sm:col-span-2"
                >
                  <Label>Nama Item</Label>
                  <Input
                    autoFocus
                    variant="secondary"
                    placeholder="cth: Kursi Kerja Ergonomis"
                  />
                </TextField>

                <TextField
                  fullWidth
                  name="quantity"
                  type="number"
                  value={quantity}
                  onChange={setQuantity}
                >
                  <Label>Qty</Label>
                  <Input variant="secondary" className="font-mono-num" min={1} />
                </TextField>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <FormSelect
                  label="Grup Rencana"
                  value={groupId || "__none__"}
                  onChange={(val) => setGroupId(val === "__none__" ? "" : val)}
                  options={groupOptions}
                  variant="secondary"
                />

                <FormSelect
                  label="Prioritas"
                  value={priority}
                  onChange={(val) => setPriority(val as PlanPriority)}
                  options={PRIORITY_OPTIONS}
                  variant="secondary"
                />

                <TextField
                  fullWidth
                  name="targetDate"
                  type="date"
                  value={targetDate}
                  onChange={setTargetDate}
                >
                  <Label>Target Tanggal</Label>
                  <Input variant="secondary" />
                </TextField>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <TextField
                  fullWidth
                  name="minBudget"
                  value={minBudgetInput}
                  onChange={setMinBudgetInput}
                >
                  <Label>Budget Min (Rp)</Label>
                  <Input
                    variant="secondary"
                    className="font-mono-num"
                    placeholder="cth: 350rb"
                  />
                  {minPreview !== null && (
                    <Description className="font-mono-num">
                      = {formatRupiah(minPreview)}
                    </Description>
                  )}
                </TextField>

                <TextField
                  fullWidth
                  name="maxBudget"
                  value={maxBudgetInput}
                  onChange={setMaxBudgetInput}
                >
                  <Label>Budget Maks (Opsional)</Label>
                  <Input
                    variant="secondary"
                    className="font-mono-num"
                    placeholder="cth: 500rb"
                  />
                  {maxPreview !== null && (
                    <Description className="font-mono-num">
                      = {formatRupiah(maxPreview)}
                    </Description>
                  )}
                </TextField>
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <FormSelect
                  label="Kategori Pengeluaran"
                  value={categoryId || "__none__"}
                  onChange={(val) =>
                    setCategoryId(val === "__none__" ? "" : val)
                  }
                  options={categoryOptions}
                  variant="secondary"
                />

                <FormSelect
                  label="Akun Rencana"
                  value={accountId || "__none__"}
                  onChange={(val) =>
                    setAccountId(val === "__none__" ? "" : val)
                  }
                  options={accountOptions}
                  variant="secondary"
                />
              </div>

              <TextField fullWidth name="note" value={note} onChange={setNote}>
                <Label>Catatan</Label>
                <TextArea
                  variant="secondary"
                  rows={2}
                  placeholder="Alasan, spesifikasi, atau catatan tambahan..."
                />
              </TextField>

              <Separator />

              <div className="flex flex-col gap-3">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="text-sm font-medium text-foreground">
                      Link Toko / Pembanding
                    </p>
                    <p className="text-xs text-muted">
                      Simpan beberapa toko untuk membandingkan harga
                    </p>
                  </div>
                  <Button
                    type="button"
                    size="sm"
                    variant="secondary"
                    onPress={addLinkRow}
                  >
                    <Plus className="size-3.5" />
                    <span>Tambah Link</span>
                  </Button>
                </div>

                {links.length === 0 ? (
                  <p className="text-xs text-muted">
                    Belum ada link toko ditambahkan.
                  </p>
                ) : (
                  <div className="flex flex-col gap-2.5">
                    {links.map((row, idx) => (
                      <Surface
                        key={row.localId}
                        variant="secondary"
                        className="flex flex-col gap-2.5 rounded-xl p-3"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="text-xs font-medium text-muted">
                            Link #{idx + 1}
                          </span>
                          <div className="flex items-center gap-1.5">
                            <Button
                              type="button"
                              size="sm"
                              variant={row.isPrimary ? "primary" : "tertiary"}
                              onPress={() => setPrimaryLinkRow(row.localId)}
                            >
                              <Star className="size-3.5" />
                              <span>{row.isPrimary ? "Utama" : "Jadikan Utama"}</span>
                            </Button>
                            <Button
                              type="button"
                              isIconOnly
                              size="sm"
                              variant="danger-soft"
                              aria-label="Hapus link"
                              onPress={() => removeLinkRow(row.localId)}
                            >
                              <Trash2 className="size-3.5" />
                            </Button>
                          </div>
                        </div>

                        <div className="grid grid-cols-1 gap-2 sm:grid-cols-3">
                          <Input
                            placeholder="Nama toko (cth: Tokopedia)"
                            value={row.title}
                            onChange={(e) =>
                              updateLinkRow(row.localId, {
                                title: e.target.value,
                              })
                            }
                          />
                          <Input
                            placeholder="https://..."
                            value={row.url}
                            onChange={(e) =>
                              updateLinkRow(row.localId, {
                                url: e.target.value,
                              })
                            }
                            className="sm:col-span-2"
                          />
                        </div>

                        <Input
                          className="font-mono-num"
                          placeholder="Harga tertera di toko (opsional, cth: 420rb)"
                          value={row.listedPriceInput}
                          onChange={(e) =>
                            updateLinkRow(row.localId, {
                              listedPriceInput: e.target.value,
                            })
                          }
                        />
                      </Surface>
                    ))}
                  </div>
                )}
              </div>
            </Modal.Body>

            <Modal.Footer className="mt-4">
              <Button
                type="button"
                variant="tertiary"
                size="sm"
                isDisabled={isSubmitting}
                onPress={() => onOpenChange(false)}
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
                ) : isEditing ? (
                  "Simpan Perubahan"
                ) : (
                  "Simpan Rencana"
                )}
              </Button>
            </Modal.Footer>
          </form>
        </Modal.Dialog>
      </Modal.Container>
    </Modal.Backdrop>
  );
}
