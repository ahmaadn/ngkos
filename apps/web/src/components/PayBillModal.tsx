import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Alert,
  Button,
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
import type { Account, RecurringBillStatus } from "../types/schema";
import { formatRupiah, parseAmount, tryParseAmount } from "../utils/currency";
import { getTodayIso, isValidIsoDate } from "../utils/date";
import { FormSelect } from "./FormSelect";

interface PayBillModalProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  billStatus: RecurringBillStatus | null;
  onPaid: () => void;
}

export function PayBillModal({
  isOpen,
  onOpenChange,
  billStatus,
  onPaid,
}: PayBillModalProps) {
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [amountInput, setAmountInput] = useState("");
  const [accountId, setAccountId] = useState("");
  const [txDate, setTxDate] = useState(() => getTodayIso());
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (!isOpen || !billStatus) return;
    let active = true;

    async function load() {
      const accs = await ngkosService.listAccounts({ activeOnly: true });
      if (!active) return;
      setAccounts(accs);
      setError(null);

      const preferred =
        accs.find((a) => a.id === billStatus?.bill.default_account_id) ??
        accs.find(
          (a) => a.name.toLowerCase() === DEFAULT_ACCOUNT_NAME.toLowerCase()
        ) ??
        accs[0];

      setAmountInput(String(billStatus!.bill.amount));
      setAccountId(preferred ? String(preferred.id) : "");
      setTxDate(getTodayIso());
      setNote(`Bayar ${billStatus!.bill.name}`);
    }

    void load();
    return () => {
      active = false;
    };
  }, [isOpen, billStatus]);

  const parsedPreview = useMemo(
    () => (amountInput.trim() ? tryParseAmount(amountInput) : null),
    [amountInput]
  );

  const accountOptions = useMemo(
    () => accounts.map((acc) => ({ id: String(acc.id), label: acc.name })),
    [accounts]
  );

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!billStatus) return;
    setError(null);

    try {
      const amount = parseAmount(amountInput, {
        fieldLabel: "Nominal tagihan",
      });
      const resolvedAccountId = Number.parseInt(accountId, 10);
      if (!Number.isInteger(resolvedAccountId)) {
        throw new Error("Pilih akun pembayaran.");
      }
      if (!isValidIsoDate(txDate)) {
        throw new Error("Tanggal pembayaran tidak valid.");
      }
      if (!note.trim()) {
        throw new Error("Catatan pembayaran wajib diisi.");
      }

      setIsSubmitting(true);
      await ngkosService.payRecurringBill({
        bill_id: billStatus.bill.id,
        amount,
        account_id: resolvedAccountId,
        transaction_date: txDate,
        note: note.trim(),
      });
      onOpenChange(false);
      onPaid();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Gagal mencatat pembayaran tagihan."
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
            <Modal.Heading>
              Bayar Tagihan: {billStatus?.bill.name ?? ""}
            </Modal.Heading>
          </Modal.Header>

          <form onSubmit={handleSubmit}>
            <Modal.Body className="flex flex-col gap-4">
              {billStatus && (
                <Surface
                  variant="secondary"
                  className="rounded-xl px-3.5 py-2.5 text-xs text-muted"
                >
                  Kategori:{" "}
                  <span className="font-medium text-foreground">
                    {billStatus.category_name}
                  </span>{" "}
                  · Jatuh tempo tgl{" "}
                  <span className="font-mono-num font-medium text-foreground">
                    {billStatus.bill.due_day}
                  </span>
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
                name="amount"
                value={amountInput}
                onChange={setAmountInput}
              >
                <Label>Nominal Bayar</Label>
                <InputGroup variant="secondary">
                  <InputGroup.Prefix className="font-mono-num text-sm font-medium text-muted">
                    Rp
                  </InputGroup.Prefix>
                  <InputGroup.Input className="font-mono-num font-semibold" />
                </InputGroup>
                {parsedPreview !== null && (
                  <Description className="font-mono-num">
                    = {formatRupiah(parsedPreview)}
                  </Description>
                )}
              </TextField>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <FormSelect
                  label="Akun Sumber"
                  placeholder="Pilih akun"
                  value={accountId}
                  onChange={setAccountId}
                  options={accountOptions}
                  variant="secondary"
                  isRequired
                />

                <TextField
                  fullWidth
                  isRequired
                  name="txDate"
                  type="date"
                  value={txDate}
                  onChange={setTxDate}
                >
                  <Label>Tanggal Bayar</Label>
                  <Input variant="secondary" />
                </TextField>
              </div>

              <TextField
                fullWidth
                isRequired
                name="note"
                value={note}
                onChange={setNote}
              >
                <Label>Catatan Transaksi</Label>
                <Input variant="secondary" />
              </TextField>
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
                    <span>Menyimpan...</span>
                  </>
                ) : (
                  "Catat Pembayaran"
                )}
              </Button>
            </Modal.Footer>
          </form>
        </Modal.Dialog>
      </Modal.Container>
    </Modal.Backdrop>
  );
}
