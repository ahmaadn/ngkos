import { useMemo, useState, type FormEvent } from "react";
import { useLocation, useNavigate } from "react-router";
import {
  Alert,
  Button,
  Card,
  Chip,
  Description,
  Input,
  InputGroup,
  Label,
  Separator,
  Skeleton,
  Spinner,
  Tabs,
  TextArea,
  TextField,
} from "@heroui/react";
import {
  ArrowDownLeft,
  ArrowLeft,
  ArrowLeftRight,
  ArrowUpRight,
} from "lucide-react";
import { FormSelect } from "@/components/ui/form-select";
import { useCreateTransaction } from "@/features/transactions/api/use-transactions";
import { useAccountBalances, useCategories } from "@/hooks/use-master-data";
import { DEFAULT_ACCOUNT_NAME } from "@/lib/constants";
import {
  formatRupiah,
  getTodayIso,
  isValidIsoDate,
  parseAmount,
  tryParseAmount,
} from "@/lib/format";
import { showToast } from "@/lib/toast";
import type { TransactionType } from "@/lib/types";

const QUICK_AMOUNTS = ["15rb", "25rb", "50rb", "100rb", "250rb"] as const;

export function TransactionForm() {
  const navigate = useNavigate();
  const location = useLocation();

  const returnTo =
    typeof (location.state as { from?: unknown } | null)?.from === "string"
      ? ((location.state as { from: string }).from)
      : "/transactions";

  const {
    data: accounts = [],
    isLoading: isLoadingAccounts,
    error: accountsError,
  } = useAccountBalances({ includeInactive: false });
  const {
    data: categories = [],
    isLoading: isLoadingCategories,
    error: categoriesError,
  } = useCategories({ activeOnly: true });
  const createTransaction = useCreateTransaction();

  const isLoading = isLoadingAccounts || isLoadingCategories;
  const loadError = accountsError ?? categoriesError;

  const [txType, setTxType] = useState<TransactionType>("expense");
  const [amountInput, setAmountInput] = useState("");
  const [selectedAccountId, setAccountId] = useState<string>("");
  const [selectedToAccountId, setToAccountId] = useState<string>("");
  const [selectedCategoryId, setCategoryId] = useState<string>("");
  const [txDate, setTxDate] = useState<string>(() => getTodayIso());
  const [note, setNote] = useState("");
  const [submitError, setError] = useState<string | null>(null);
  const isSubmitting = createTransaction.isPending;

  const error =
    submitError ??
    (loadError
      ? loadError instanceof Error
        ? loadError.message
        : "Gagal memuat data akun dan kategori."
      : null);

  const defaultAccountId = useMemo(() => {
    const defaultAcc =
      accounts.find(
        (a) => a.name.toLowerCase() === DEFAULT_ACCOUNT_NAME.toLowerCase()
      ) ?? accounts[0];
    return defaultAcc ? String(defaultAcc.id) : "";
  }, [accounts]);

  const accountId =
    selectedAccountId && accounts.some((a) => String(a.id) === selectedAccountId)
      ? selectedAccountId
      : defaultAccountId;

  const toAccountId = useMemo(() => {
    if (
      selectedToAccountId &&
      selectedToAccountId !== accountId &&
      accounts.some((a) => String(a.id) === selectedToAccountId)
    ) {
      return selectedToAccountId;
    }
    const alt = accounts.find((a) => String(a.id) !== accountId);
    return alt ? String(alt.id) : "";
  }, [accounts, accountId, selectedToAccountId]);

  const selectableCategories = useMemo(() => {
    if (txType === "transfer") return [];
    return categories.filter((c) => c.type === txType);
  }, [categories, txType]);

  const categoryId = useMemo(() => {
    if (txType === "transfer") return "";
    if (
      selectedCategoryId &&
      selectableCategories.some((c) => String(c.id) === selectedCategoryId)
    ) {
      return selectedCategoryId;
    }
    return selectableCategories[0] ? String(selectableCategories[0].id) : "";
  }, [txType, selectableCategories, selectedCategoryId]);

  const parsedPreview = useMemo(
    () => (amountInput.trim() ? tryParseAmount(amountInput) : null),
    [amountInput]
  );

  const selectedAccount = useMemo(
    () => accounts.find((acc) => String(acc.id) === accountId) ?? null,
    [accounts, accountId]
  );

  const selectedToAccount = useMemo(
    () => accounts.find((acc) => String(acc.id) === toAccountId) ?? null,
    [accounts, toAccountId]
  );

  const accountOptions = useMemo(
    () =>
      accounts.map((acc) => ({
        id: String(acc.id),
        label: acc.name,
        description: `Saldo: ${formatRupiah(acc.current_balance)}`,
      })),
    [accounts]
  );

  const toAccountOptions = useMemo(
    () =>
      accounts
        .filter((acc) => String(acc.id) !== accountId)
        .map((acc) => ({
          id: String(acc.id),
          label: acc.name,
          description: `Saldo: ${formatRupiah(acc.current_balance)}`,
        })),
    [accounts, accountId]
  );

  const categoryOptions = useMemo(
    () =>
      selectableCategories.map((cat) => ({
        id: String(cat.id),
        label: cat.name,
      })),
    [selectableCategories]
  );

  const handleBack = () => {
    if (window.history.length > 1) {
      navigate(-1);
    } else {
      navigate(returnTo, { replace: true });
    }
  };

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

      if (txType === "transfer") {
        const destId = Number.parseInt(toAccountId, 10);
        if (!Number.isInteger(destId)) {
          throw new Error("Pilih akun tujuan transfer.");
        }
        if (destId === sourceId) {
          throw new Error("Akun asal dan akun tujuan tidak boleh sama.");
        }

        await createTransaction.mutateAsync({
          type: "transfer",
          amount: parsedAmount,
          account_id: sourceId,
          to_account_id: destId,
          category_id: null,
          note: note.trim(),
          transaction_date: txDate,
        });
      } else {
        const catId = Number.parseInt(categoryId, 10);
        if (!Number.isInteger(catId)) {
          throw new Error("Pilih kategori terlebih dahulu.");
        }

        await createTransaction.mutateAsync({
          type: txType,
          amount: parsedAmount,
          account_id: sourceId,
          to_account_id: null,
          category_id: catId,
          note: note.trim(),
          transaction_date: txDate,
        });
      }

      showToast("Transaksi berhasil dicatat.");
      navigate(returnTo, { replace: true });
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Gagal menyimpan transaksi."
      );
    }
  };

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-col gap-5">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Button
            isIconOnly
            variant="secondary"
            size="sm"
            aria-label="Kembali"
            onPress={handleBack}
          >
            <ArrowLeft className="size-4" />
          </Button>
          <div>
            <h2 className="text-lg font-semibold tracking-tight text-foreground">
              Catat Transaksi Baru
            </h2>
            <p className="text-xs text-muted">
              Catat pengeluaran harian, pemasukan, atau transfer antar akun.
            </p>
          </div>
        </div>
      </div>

      {isLoading ? (
        <Card variant="default">
          <Card.Content className="flex flex-col gap-4 p-5">
            <Skeleton className="h-10 w-full rounded-lg" />
            <Skeleton className="h-24 w-full rounded-lg" />
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <Skeleton className="h-14 w-full rounded-lg" />
              <Skeleton className="h-14 w-full rounded-lg" />
            </div>
            <Skeleton className="h-14 w-full rounded-lg" />
          </Card.Content>
        </Card>
      ) : (
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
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

          {/* Hero Nominal Card */}
          <Card variant="default">
            <Card.Content className="flex flex-col gap-3 p-5">
              <TextField
                fullWidth
                isRequired
                name="amount"
                value={amountInput}
                onChange={setAmountInput}
              >
                <Label>Nominal</Label>
                <InputGroup variant="secondary">
                  <InputGroup.Prefix className="font-mono-num text-base font-medium text-muted">
                    Rp
                  </InputGroup.Prefix>
                  <InputGroup.Input
                    autoFocus
                    className="font-mono-num py-2 text-2xl font-bold tracking-tight"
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

              <div className="flex flex-wrap items-center gap-1.5">
                {QUICK_AMOUNTS.map((preset) => (
                  <Button
                    key={preset}
                    type="button"
                    size="sm"
                    variant={amountInput === preset ? "primary" : "secondary"}
                    className="font-mono-num h-7 px-2.5 text-xs"
                    onPress={() => setAmountInput(preset)}
                  >
                    {preset}
                  </Button>
                ))}
              </div>
            </Card.Content>
          </Card>

          {/* Details Card */}
          <Card variant="default">
            <Card.Content className="flex flex-col gap-4 p-5">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <FormSelect
                  label={
                    txType === "transfer"
                      ? "Dari Akun"
                      : txType === "income"
                        ? "Masuk ke Akun"
                        : "Sumber Akun"
                  }
                  placeholder="Pilih akun"
                  description={
                    selectedAccount
                      ? `Saldo saat ini: ${formatRupiah(selectedAccount.current_balance)}`
                      : undefined
                  }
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
                    description={
                      selectedToAccount
                        ? `Saldo saat ini: ${formatRupiah(selectedToAccount.current_balance)}`
                        : undefined
                    }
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

              <Separator />

              <div className="flex flex-col gap-4">
                <TextField
                  fullWidth
                  isRequired
                  name="note"
                  value={note}
                  onChange={setNote}
                >
                  <Label>Catatan</Label>
                  <TextArea
                    variant="secondary"
                    rows={3}
                    placeholder="cth: Makan siang warteg, kopi, atau detail transaksi"
                  />
                </TextField>

                <TextField
                  fullWidth
                  isRequired
                  name="txDate"
                  type="date"
                  value={txDate}
                  onChange={setTxDate}
                  className="sm:max-w-xs"
                >
                  <Label>Tanggal</Label>
                  <Input variant="secondary" />
                </TextField>
              </div>
            </Card.Content>
          </Card>

          <div className="flex items-center justify-end gap-2 pt-1">
            <Button
              type="button"
              variant="tertiary"
              isDisabled={isSubmitting}
              onPress={handleBack}
            >
              Batal
            </Button>
            <Button type="submit" variant="primary" isDisabled={isSubmitting}>
              {isSubmitting ? (
                <>
                  <Spinner color="current" size="sm" />
                  <span>Menyimpan...</span>
                </>
              ) : (
                "Simpan Transaksi"
              )}
            </Button>
          </div>
        </form>
      )}
    </div>
  );
}
