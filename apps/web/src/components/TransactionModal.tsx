import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Alert,
  Button,
  Chip,
  Description,
  Input,
  InputGroup,
  Label,
  Modal,
  Separator,
  Spinner,
  Tabs,
  TextField,
} from "@heroui/react";
import { ArrowDownLeft, ArrowLeftRight, ArrowUpRight } from "lucide-react";
import { DEFAULT_ACCOUNT_NAME } from "../config/constants";
import { ngkosService, type NgkosService } from "../services/ngkosService";
import type {
  Account,
  Category,
  TransactionDetail,
  TransactionType,
} from "../types/schema";
import { formatRupiah, parseAmount, tryParseAmount } from "../utils/currency";
import { getTodayIso, isValidIsoDate } from "../utils/date";
import { FormSelect } from "./FormSelect";

interface TransactionModalProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  transaction?: TransactionDetail | null;
  onSaved: () => void;
  service?: NgkosService;
}

const QUICK_AMOUNTS = ["15rb", "25rb", "50rb", "100rb", "250rb"] as const;

export function TransactionModal({
  isOpen,
  onOpenChange,
  transaction = null,
  onSaved,
  service = ngkosService,
}: TransactionModalProps) {
  const isEditing = Boolean(transaction);

  const [accounts, setAccounts] = useState<Account[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);

  const [txType, setTxType] = useState<TransactionType>("expense");
  const [amountInput, setAmountInput] = useState("");
  const [accountId, setAccountId] = useState<string>("");
  const [toAccountId, setToAccountId] = useState<string>("");
  const [categoryId, setCategoryId] = useState<string>("");
  const [txDate, setTxDate] = useState<string>(() => getTodayIso());
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    let active = true;

    async function loadMasterData() {
      const [allAcc, allCat] = await Promise.all([
        service.listAccounts({ activeOnly: false }),
        service.listCategories({ activeOnly: false }),
      ]);
      if (!active) return;

      setAccounts(allAcc);
      setCategories(allCat);
      setError(null);

      if (transaction) {
        setTxType(transaction.type);
        setAmountInput(String(transaction.amount));
        setAccountId(String(transaction.account_id));
        setToAccountId(
          transaction.to_account_id ? String(transaction.to_account_id) : ""
        );
        setCategoryId(
          transaction.category_id ? String(transaction.category_id) : ""
        );
        setTxDate(transaction.transaction_date);
        setNote(transaction.note);
      } else {
        const activeAccounts = allAcc.filter((a) => a.is_active);
        const defaultAcc =
          activeAccounts.find(
            (a) => a.name.toLowerCase() === DEFAULT_ACCOUNT_NAME.toLowerCase()
          ) ?? activeAccounts[0];
        const secondAcc = activeAccounts.find((a) => a.id !== defaultAcc?.id);
        const defaultExpenseCat = allCat.find(
          (c) => c.is_active && c.type === "expense"
        );

        setTxType("expense");
        setAmountInput("");
        setAccountId(defaultAcc ? String(defaultAcc.id) : "");
        setToAccountId(secondAcc ? String(secondAcc.id) : "");
        setCategoryId(defaultExpenseCat ? String(defaultExpenseCat.id) : "");
        setTxDate(getTodayIso());
        setNote("");
      }
    }

    void loadMasterData();
    return () => {
      active = false;
    };
  }, [isOpen, transaction, service]);

  const selectableAccounts = useMemo(() => {
    return accounts.filter(
      (a) =>
        a.is_active ||
        (transaction &&
          (a.id === transaction.account_id ||
            a.id === transaction.to_account_id))
    );
  }, [accounts, transaction]);

  const selectableCategories = useMemo(() => {
    if (txType === "transfer") return [];
    return categories.filter(
      (c) =>
        c.type === txType &&
        (c.is_active || (transaction && c.id === transaction.category_id))
    );
  }, [categories, txType, transaction]);

  useEffect(() => {
    if (txType === "transfer") return;
    const stillValid = selectableCategories.some(
      (c) => String(c.id) === categoryId
    );
    if (!stillValid) {
      setCategoryId(
        selectableCategories[0] ? String(selectableCategories[0].id) : ""
      );
    }
  }, [txType, selectableCategories, categoryId]);

  useEffect(() => {
    if (txType !== "transfer") return;
    if (!toAccountId || toAccountId === accountId) {
      const alt = selectableAccounts.find((a) => String(a.id) !== accountId);
      if (alt) setToAccountId(String(alt.id));
    }
  }, [txType, accountId, toAccountId, selectableAccounts]);

  const parsedPreview = useMemo(
    () => (amountInput.trim() ? tryParseAmount(amountInput) : null),
    [amountInput]
  );

  const accountOptions = useMemo(
    () =>
      selectableAccounts.map((acc) => ({
        id: String(acc.id),
        label: `${acc.name}${!acc.is_active ? " (nonaktif)" : ""}`,
      })),
    [selectableAccounts]
  );

  const toAccountOptions = useMemo(
    () =>
      selectableAccounts
        .filter((acc) => String(acc.id) !== accountId)
        .map((acc) => ({
          id: String(acc.id),
          label: `${acc.name}${!acc.is_active ? " (nonaktif)" : ""}`,
        })),
    [selectableAccounts, accountId]
  );

  const categoryOptions = useMemo(
    () =>
      selectableCategories.map((cat) => ({
        id: String(cat.id),
        label: `${cat.name}${!cat.is_active ? " (nonaktif)" : ""}`,
      })),
    [selectableCategories]
  );

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    try {
      const parsedAmount = parseAmount(amountInput, {
        fieldLabel: "Nominal transaksi",
      });
      if (!isValidIsoDate(txDate)) {
        throw new Error("Tanggal transaksi tidak valid.");
      }
      if (!note.trim()) {
        throw new Error("Catatan transaksi wajib diisi.");
      }
      const sourceId = Number.parseInt(accountId, 10);
      if (!Number.isInteger(sourceId)) {
        throw new Error("Pilih akun sumber terlebih dahulu.");
      }

      setIsSubmitting(true);

      if (txType === "transfer") {
        const destId = Number.parseInt(toAccountId, 10);
        if (!Number.isInteger(destId)) {
          throw new Error("Pilih akun tujuan transfer.");
        }
        if (destId === sourceId) {
          throw new Error("Akun asal dan akun tujuan tidak boleh sama.");
        }

        if (transaction) {
          await service.updateTransaction(transaction.id, {
            type: "transfer",
            amount: parsedAmount,
            account_id: sourceId,
            to_account_id: destId,
            category_id: null,
            recurring_bill_id: null,
            note: note.trim(),
            transaction_date: txDate,
          });
        } else {
          await service.createTransaction({
            type: "transfer",
            amount: parsedAmount,
            account_id: sourceId,
            to_account_id: destId,
            category_id: null,
            note: note.trim(),
            transaction_date: txDate,
          });
        }
      } else {
        const catId = Number.parseInt(categoryId, 10);
        if (!Number.isInteger(catId)) {
          throw new Error("Pilih kategori terlebih dahulu.");
        }

        if (transaction) {
          await service.updateTransaction(transaction.id, {
            type: txType,
            amount: parsedAmount,
            account_id: sourceId,
            to_account_id: null,
            category_id: catId,
            note: note.trim(),
            transaction_date: txDate,
          });
        } else {
          await service.createTransaction({
            type: txType,
            amount: parsedAmount,
            account_id: sourceId,
            to_account_id: null,
            category_id: catId,
            note: note.trim(),
            transaction_date: txDate,
          });
        }
      }

      onOpenChange(false);
      onSaved();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Gagal menyimpan transaksi."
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
              {isEditing ? "Edit Transaksi" : "Catat Transaksi Baru"}
            </Modal.Heading>
            <p className="text-xs text-muted">
              Catat pengeluaran harian, pemasukan, atau transfer antar akun.
            </p>
          </Modal.Header>

          <form onSubmit={handleSubmit}>
            <Modal.Body className="flex flex-col gap-4 pt-1">
              <Tabs
                selectedKey={txType}
                onSelectionChange={(key) =>
                  setTxType(String(key) as TransactionType)
                }
              >
                <Tabs.ListContainer>
                  <Tabs.List aria-label="Tipe transaksi" className="w-full">
                    <Tabs.Tab id="expense">
                      <span className="inline-flex items-center gap-1.5">
                        <ArrowUpRight className="size-3.5 text-danger" />
                        <span>Pengeluaran</span>
                      </span>
                      <Tabs.Indicator />
                    </Tabs.Tab>
                    <Tabs.Tab id="income">
                      <span className="inline-flex items-center gap-1.5">
                        <ArrowDownLeft className="size-3.5 text-success" />
                        <span>Pemasukan</span>
                      </span>
                      <Tabs.Indicator />
                    </Tabs.Tab>
                    <Tabs.Tab id="transfer">
                      <span className="inline-flex items-center gap-1.5">
                        <ArrowLeftRight className="size-3.5 text-muted" />
                        <span>Transfer</span>
                      </span>
                      <Tabs.Indicator />
                    </Tabs.Tab>
                  </Tabs.List>
                </Tabs.ListContainer>
              </Tabs>

              {error && (
                <Alert status="danger">
                  <Alert.Indicator />
                  <Alert.Content>
                    <Alert.Description>{error}</Alert.Description>
                  </Alert.Content>
                </Alert>
              )}

              <div className="flex flex-col gap-2">
                <TextField
                  fullWidth
                  isRequired
                  name="amount"
                  value={amountInput}
                  onChange={setAmountInput}
                >
                  <Label>Nominal</Label>
                  <InputGroup variant="secondary">
                    <InputGroup.Prefix className="font-mono-num text-sm font-medium text-muted">
                      Rp
                    </InputGroup.Prefix>
                    <InputGroup.Input
                      autoFocus
                      className="font-mono-num text-base font-semibold"
                      placeholder="25.000 atau 25rb"
                    />
                    {parsedPreview !== null && (
                      <InputGroup.Suffix>
                        <Chip size="sm" variant="soft" color="accent">
                          <Chip.Label className="font-mono-num">
                            {formatRupiah(parsedPreview)}
                          </Chip.Label>
                        </Chip>
                      </InputGroup.Suffix>
                    )}
                  </InputGroup>
                  <Description>
                    Bisa gunakan singkatan seperti 25rb atau 1,5jt.
                  </Description>
                </TextField>

                {!isEditing && (
                  <div className="flex flex-wrap items-center gap-1.5">
                    {QUICK_AMOUNTS.map((preset) => (
                      <Button
                        key={preset}
                        type="button"
                        size="sm"
                        variant="secondary"
                        className="font-mono-num h-7 px-2.5 text-xs"
                        onPress={() => setAmountInput(preset)}
                      >
                        {preset}
                      </Button>
                    ))}
                  </div>
                )}
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <FormSelect
                  label={
                    txType === "transfer"
                      ? "Dari Akun"
                      : txType === "income"
                        ? "Masuk ke Akun"
                        : "Sumber Akun"
                  }
                  placeholder="Pilih akun"
                  value={accountId}
                  onChange={setAccountId}
                  options={accountOptions}
                  variant="secondary"
                  isRequired
                />

                {txType === "transfer" ? (
                  <FormSelect
                    label="Ke Akun Tujuan"
                    placeholder="Pilih akun tujuan"
                    value={toAccountId}
                    onChange={setToAccountId}
                    options={toAccountOptions}
                    variant="secondary"
                    isRequired
                  />
                ) : (
                  <FormSelect
                    label="Kategori"
                    placeholder="Pilih kategori"
                    value={categoryId}
                    onChange={setCategoryId}
                    options={categoryOptions}
                    variant="secondary"
                    isRequired
                  />
                )}
              </div>

              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <TextField
                  fullWidth
                  isRequired
                  name="note"
                  value={note}
                  onChange={setNote}
                  className="sm:col-span-2"
                >
                  <Label>Catatan</Label>
                  <Input
                    variant="secondary"
                    placeholder="cth: Makan siang warteg"
                  />
                </TextField>

                <TextField
                  fullWidth
                  isRequired
                  name="txDate"
                  type="date"
                  value={txDate}
                  onChange={setTxDate}
                >
                  <Label>Tanggal</Label>
                  <Input variant="secondary" />
                </TextField>
              </div>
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
                ) : isEditing ? (
                  "Simpan Perubahan"
                ) : (
                  "Simpan Transaksi"
                )}
              </Button>
            </Modal.Footer>
          </form>
        </Modal.Dialog>
      </Modal.Container>
    </Modal.Backdrop>
  );
}
