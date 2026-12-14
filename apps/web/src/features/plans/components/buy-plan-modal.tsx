import { useMemo, useState, type FormEvent } from "react";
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
import { FormSelect } from "@/components/ui/form-select";
import { useMarkPlanBought } from "@/features/plans/api/use-plans";
import { useAccounts, useCategories } from "@/hooks/use-master-data";
import { DEFAULT_ACCOUNT_NAME } from "@/lib/constants";
import {
  formatRupiah,
  getTodayIso,
  isValidIsoDate,
  parseAmount,
  tryParseAmount,
} from "@/lib/format";
import type { PlanDetail } from "@/lib/types";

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
  return (
    <Modal.Backdrop
      isOpen={isOpen}
      onOpenChange={onOpenChange}
      variant="blur"
    >
      <Modal.Container size="md" placement="center">
        {isOpen && plan ? (
          <BuyPlanModalDialog
            key={plan.id}
            plan={plan}
            onOpenChange={onOpenChange}
            onBought={onBought}
          />
        ) : null}
      </Modal.Container>
    </Modal.Backdrop>
  );
}

function BuyPlanModalDialog({
  plan,
  onOpenChange,
  onBought,
}: {
  plan: PlanDetail;
  onOpenChange: (open: boolean) => void;
  onBought: () => void;
}) {
  const { data: accounts = [] } = useAccounts({ activeOnly: true });
  const { data: categories = [] } = useCategories({
    type: "expense",
    activeOnly: true,
  });
  const markPlanBought = useMarkPlanBought();

  const primaryLink = plan.links.find((l) => l.is_primary) ?? plan.links[0];
  const suggestedPrice =
    primaryLink?.listed_price ?? (plan.min_budget > 0 ? plan.min_budget : null);

  const [actualPriceInput, setActualPriceInput] = useState(() =>
    suggestedPrice ? String(suggestedPrice) : ""
  );
  const [purchasedAt, setPurchasedAt] = useState(() => getTodayIso());
  const [selectedAccountId, setAccountId] = useState("");
  const [selectedCategoryId, setCategoryId] = useState("");
  const [recordTransaction, setRecordTransaction] = useState(true);
  const [note, setNote] = useState(() => `Beli: ${plan.name}`);
  const [error, setError] = useState<string | null>(null);
  const isSubmitting = markPlanBought.isPending;

  const preferredAcc =
    accounts.find((a) => a.id === plan.account_id) ??
    accounts.find(
      (a) => a.name.toLowerCase() === DEFAULT_ACCOUNT_NAME.toLowerCase()
    ) ??
    accounts[0];
  const preferredCat =
    categories.find((c) => c.id === plan.category_id) ??
    categories.find((c) => c.name.toLowerCase() === "lain-lain") ??
    categories[0];

  const accountId =
    selectedAccountId || (preferredAcc ? String(preferredAcc.id) : "");
  const categoryId =
    selectedCategoryId || (preferredCat ? String(preferredCat.id) : "");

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

      await markPlanBought.mutateAsync({
        planId: plan.id,
        input: {
          actual_price: actualPrice,
          purchased_at: purchasedAt,
          account_id: resolvedAccId,
          record_transaction: recordTransaction,
          category_id: resolvedCatId,
          note: note.trim() || `Beli: ${plan.name}`,
        },
      });
      onOpenChange(false);
      onBought();
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Gagal menyelesaikan status pembelian."
      );
    }
  };

  return (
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
  );
}
