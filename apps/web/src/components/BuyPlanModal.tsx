import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Alert,
  Button,
  Checkbox,
  Description,
  Input,
  InputGroup,
  Label,
  Modal,
  Separator,
  Spinner,
  Surface,
  TextField,
} from "@heroui/react";
import { DEFAULT_ACCOUNT_NAME } from "../config/constants";
import { ngkosService } from "../services/ngkosService";
import type { Account, Category, PlanDetail } from "../types/schema";
import { formatRupiah, parseAmount, tryParseAmount } from "../utils/currency";
import { getTodayIso, isValidIsoDate } from "../utils/date";
import { FormSelect } from "./FormSelect";

interface BuyPlanModalProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  plan: PlanDetail | null;
  onBought: () => void;
}

export function BuyPlanModal({
  isOpen,
  onOpenChange,
  plan,
  onBought,
}: BuyPlanModalProps) {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);

  const [actualPriceInput, setActualPriceInput] = useState("");
  const [purchasedAt, setPurchasedAt] = useState(() => getTodayIso());
  const [accountId, setAccountId] = useState("");
  const [categoryId, setCategoryId] = useState("");
  const [recordTransaction, setRecordTransaction] = useState(true);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (!isOpen || !plan) return;
    let active = true;

    async function load() {
      const [accs, cats] = await Promise.all([
        ngkosService.listAccounts({ activeOnly: true }),
        ngkosService.listCategories({ type: "expense", activeOnly: true }),
      ]);
      if (!active) return;

      setAccounts(accs);
      setCategories(cats);
      setError(null);

      const primaryLink =
        plan!.links.find((l) => l.is_primary) ?? plan!.links[0];
      const suggestedPrice =
        primaryLink?.listed_price ??
        (plan!.min_budget > 0 ? plan!.min_budget : null);

      const preferredAcc =
        accs.find((a) => a.id === plan!.account_id) ??
        accs.find(
          (a) => a.name.toLowerCase() === DEFAULT_ACCOUNT_NAME.toLowerCase()
        ) ??
        accs[0];
      const preferredCat =
        cats.find((c) => c.id === plan!.category_id) ??
        cats.find((c) => c.name.toLowerCase() === "lain-lain") ??
        cats[0];

      setActualPriceInput(suggestedPrice ? String(suggestedPrice) : "");
      setPurchasedAt(getTodayIso());
      setAccountId(preferredAcc ? String(preferredAcc.id) : "");
      setCategoryId(preferredCat ? String(preferredCat.id) : "");
      setRecordTransaction(true);
      setNote(`Beli: ${plan!.name}`);
    }

    void load();
    return () => {
      active = false;
    };
  }, [isOpen, plan]);

  const parsedPreview = useMemo(
    () => (actualPriceInput.trim() ? tryParseAmount(actualPriceInput) : null),
    [actualPriceInput]
  );

  const accountOptions = useMemo(
    () => accounts.map((acc) => ({ id: String(acc.id), label: acc.name })),
    [accounts]
  );

  const categoryOptions = useMemo(
    () => categories.map((cat) => ({ id: String(cat.id), label: cat.name })),
    [categories]
  );

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!plan) return;
    setError(null);

    try {
      const actualPrice = parseAmount(actualPriceInput, {
        fieldLabel: "Harga waktu beli",
      });
      if (!isValidIsoDate(purchasedAt)) {
        throw new Error("Tanggal pembelian tidak valid.");
      }

      const resolvedAccId = accountId ? Number.parseInt(accountId, 10) : null;
      const resolvedCatId = categoryId
        ? Number.parseInt(categoryId, 10)
        : null;

      if (recordTransaction && resolvedAccId === null) {
        throw new Error(
          "Pilih akun sumber untuk mencatat transaksi pengeluaran."
        );
      }

      setIsSubmitting(true);
      await ngkosService.markPlanBought(plan.id, {
        actual_price: actualPrice,
        purchased_at: purchasedAt,
        account_id: resolvedAccId,
        record_transaction: recordTransaction,
        category_id: resolvedCatId,
        note: note.trim() || `Beli: ${plan.name}`,
      });
      onOpenChange(false);
      onBought();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Gagal menyelesaikan status pembelian."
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
      <Modal.Container size="md" placement="center">
        <Modal.Dialog>
          <Modal.CloseTrigger />
          <Modal.Header>
            <Modal.Heading>Tandai Sudah Dibeli</Modal.Heading>
          </Modal.Header>

          <form onSubmit={handleSubmit}>
            <Modal.Body className="flex flex-col gap-4">
              {plan && (
                <Surface
                  variant="secondary"
                  className="rounded-xl px-3.5 py-2.5"
                >
                  <div className="text-sm font-medium text-foreground">
                    {plan.name}{" "}
                    {plan.quantity > 1 && (
                      <span className="text-xs text-muted">
                        (x{plan.quantity})
                      </span>
                    )}
                  </div>
                  <div className="font-mono-num text-xs text-muted">
                    Estimasi:{" "}
                    {plan.max_budget !== null &&
                    plan.max_budget !== plan.min_budget
                      ? `${formatRupiah(plan.min_budget)} – ${formatRupiah(plan.max_budget)}`
                      : formatRupiah(plan.min_budget)}
                  </div>
                </Surface>
              )}

              {error && (
                <Alert status="danger">
                  <Alert.Indicator />
                  <Alert.Content>
                    <Alert.Description>{error}</Alert.Description>
                  </Alert.Content>
                </Alert>
              )}

              <TextField
                fullWidth
                isRequired
                name="actualPrice"
                value={actualPriceInput}
                onChange={setActualPriceInput}
              >
                <Label>Harga Waktu Beli</Label>
                <InputGroup variant="secondary">
                  <InputGroup.Prefix className="font-mono-num text-sm font-medium text-muted">
                    Rp
                  </InputGroup.Prefix>
                  <InputGroup.Input
                    autoFocus
                    className="font-mono-num font-semibold"
                    placeholder="cth: 250rb, 1,2jt"
                  />
                </InputGroup>
                <Description className="font-mono-num">
                  {parsedPreview !== null
                    ? `= ${formatRupiah(parsedPreview)}`
                    : "Contoh: 250rb, 1,2jt"}
                </Description>
              </TextField>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <TextField
                  fullWidth
                  isRequired
                  name="purchasedAt"
                  type="date"
                  value={purchasedAt}
                  onChange={setPurchasedAt}
                >
                  <Label>Tanggal Beli</Label>
                  <Input variant="secondary" />
                </TextField>

                <FormSelect
                  label="Akun Pembayaran"
                  placeholder="Pilih akun"
                  value={accountId}
                  onChange={setAccountId}
                  options={accountOptions}
                  variant="secondary"
                />
              </div>

              <Surface variant="secondary" className="rounded-xl p-3.5">
                <Checkbox
                  isSelected={recordTransaction}
                  onChange={setRecordTransaction}
                >
                  <Checkbox.Control>
                    <Checkbox.Indicator />
                  </Checkbox.Control>
                  <Checkbox.Content>
                    <Label>Catat otomatis ke Transaksi Pengeluaran</Label>
                  </Checkbox.Content>
                </Checkbox>

                {recordTransaction && (
                  <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
                    <FormSelect
                      label="Kategori Pengeluaran"
                      placeholder="Pilih kategori"
                      value={categoryId}
                      onChange={setCategoryId}
                      options={categoryOptions}
                      variant="primary"
                    />
                    <TextField
                      fullWidth
                      name="note"
                      value={note}
                      onChange={setNote}
                    >
                      <Label>Catatan Transaksi</Label>
                      <Input />
                    </TextField>
                  </div>
                )}
              </Surface>
            </Modal.Body>

            <Separator className="mt-4" />

            <Modal.Footer className="pt-3">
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
                    <span>Memproses...</span>
                  </>
                ) : (
                  "Konfirmasi Dibeli"
                )}
              </Button>
            </Modal.Footer>
          </form>
        </Modal.Dialog>
      </Modal.Container>
    </Modal.Backdrop>
  );
}
