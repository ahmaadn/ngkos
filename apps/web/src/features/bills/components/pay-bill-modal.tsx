import { useMemo, useState, type FormEvent } from "react";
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
import { FormSelect } from "@/components/ui/form-select";
import { usePayBill } from "@/features/bills/api/use-bills";
import { useAccounts } from "@/hooks/use-master-data";
import { DEFAULT_ACCOUNT_NAME } from "@/lib/constants";
import {
  formatRupiah,
  getTodayIso,
  isValidIsoDate,
  parseAmount,
  tryParseAmount,
} from "@/lib/format";
import type { RecurringBillStatus } from "@/lib/types";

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
  return (
    <Modal.Backdrop
      isOpen={isOpen}
      onOpenChange={onOpenChange}
      variant="blur"
    >
      <Modal.Container size="md" placement="center">
        {isOpen && billStatus ? (
          <PayBillModalDialog
            key={billStatus.bill.id}
            billStatus={billStatus}
            onOpenChange={onOpenChange}
            onPaid={onPaid}
          />
        ) : null}
      </Modal.Container>
    </Modal.Backdrop>
  );
}

function PayBillModalDialog({
  billStatus,
  onOpenChange,
  onPaid,
}: {
  billStatus: RecurringBillStatus;
  onOpenChange: (open: boolean) => void;
  onPaid: () => void;
}) {
  const { data: accounts = [] } = useAccounts({ activeOnly: true });
  const payBill = usePayBill();

  const [amountInput, setAmountInput] = useState(() =>
    String(billStatus.bill.amount)
  );
  const [selectedAccountId, setAccountId] = useState("");
  const [txDate, setTxDate] = useState(() => getTodayIso());
  const [note, setNote] = useState(() => `Bayar ${billStatus.bill.name}`);
  const [error, setError] = useState<string | null>(null);
  const isSubmitting = payBill.isPending;

  const preferred =
    accounts.find((a) => a.id === billStatus.bill.default_account_id) ??
    accounts.find(
      (a) => a.name.toLowerCase() === DEFAULT_ACCOUNT_NAME.toLowerCase()
    ) ??
    accounts[0];

  const accountId =
    selectedAccountId || (preferred ? String(preferred.id) : "");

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

      await payBill.mutateAsync({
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
    }
  };

  return (
        <Modal.Dialog>
          <Modal.CloseTrigger />
          <Modal.Header>
            <Modal.Heading>
              Bayar Tagihan: {billStatus.bill.name}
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
  );
}
