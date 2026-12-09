import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router";
import {
  Button,
  Card,
  Chip,
  EmptyState,
  Input,
  SearchField,
  Separator,
  Skeleton,
  Table,
  Tabs,
  TextField,
  Tooltip,
} from "@heroui/react";
import {
  ArrowRight,
  Download,
  Pencil,
  Plus,
  Trash2,
} from "lucide-react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { FormSelect } from "../components/FormSelect";
import { TransactionModal } from "../components/TransactionModal";
import { useApp } from "../context/AppContext";
import { downloadTextFile, ngkosService } from "../services/ngkosService";
import type {
  Account,
  Category,
  TransactionDetail,
  TransactionType,
} from "../types/schema";
import { formatRupiah } from "../utils/currency";
import { formatDateId, formatMonthLabel } from "../utils/date";

const TYPE_LABELS: Record<TransactionType, string> = {
  expense: "Pengeluaran",
  income: "Pemasukan",
  transfer: "Transfer",
};

const TYPE_FILTER_OPTIONS = [
  { id: "all", label: "Semua Tipe" },
  { id: "expense", label: "Pengeluaran" },
  { id: "income", label: "Pemasukan" },
  { id: "transfer", label: "Transfer" },
] as const;

export function TransactionsPage() {
  const navigate = useNavigate();
  const { activeMonth, dataVersion, notifyDataChanged, showToast } = useApp();

  const [transactions, setTransactions] = useState<TransactionDetail[]>([]);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const [dateMode, setDateMode] = useState<"month" | "range">("month");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState<TransactionType | "all">("all");
  const [accountFilter, setAccountFilter] = useState("");
  const [categoryFilter, setCategoryFilter] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [editingTx, setEditingTx] = useState<TransactionDetail | null>(null);
  const [deletingTx, setDeletingTx] = useState<TransactionDetail | null>(null);
  const [isDeleting, setIsDeleting] = useState(false);

  useEffect(() => {
    let active = true;

    async function loadMaster() {
      const [accs, cats] = await Promise.all([
        ngkosService.listAccounts({ activeOnly: false }),
        ngkosService.listCategories({ activeOnly: false }),
      ]);
      if (!active) return;
      setAccounts(accs);
      setCategories(cats);
    }

    void loadMaster();
    return () => {
      active = false;
    };
  }, [dataVersion]);

  useEffect(() => {
    let active = true;
    setIsLoading(true);

    async function loadTransactions() {
      const rows = await ngkosService.listTransactionDetails({
        month: dateMode === "month" ? activeMonth : null,
        date_from: dateMode === "range" && dateFrom ? dateFrom : null,
        date_to: dateMode === "range" && dateTo ? dateTo : null,
        search: search.trim() || null,
        type: typeFilter === "all" ? null : typeFilter,
        account_id: accountFilter ? Number.parseInt(accountFilter, 10) : null,
        category_id: categoryFilter
          ? Number.parseInt(categoryFilter, 10)
          : null,
      });
      if (!active) return;
      setTransactions(rows);
      setIsLoading(false);
    }

    void loadTransactions();
    return () => {
      active = false;
    };
  }, [
    activeMonth,
    dataVersion,
    dateMode,
    dateFrom,
    dateTo,
    search,
    typeFilter,
    accountFilter,
    categoryFilter,
  ]);

  const totals = useMemo(() => {
    let income = 0;
    let expense = 0;
    for (const tx of transactions) {
      if (tx.type === "income") income += tx.amount;
      if (tx.type === "expense") expense += tx.amount;
    }
    return { income, expense };
  }, [transactions]);

  const accountOptions = useMemo(
    () => [
      { id: "__all__", label: "Semua Akun" },
      ...accounts.map((acc) => ({ id: String(acc.id), label: acc.name })),
    ],
    [accounts]
  );

  const categoryOptions = useMemo(
    () => [
      { id: "__all__", label: "Semua Kategori" },
      ...categories.map((cat) => ({
        id: String(cat.id),
        label: `${cat.name} (${cat.type === "income" ? "Masuk" : "Keluar"})`,
      })),
    ],
    [categories]
  );

  const handleExportCsv = () => {
    const csv = ngkosService.exportTransactionsCsv(transactions);
    const suffix = dateMode === "month" ? activeMonth : "rentang";
    downloadTextFile(
      `ngkos-transaksi-${suffix}.csv`,
      csv,
      "text/csv;charset=utf-8;"
    );
    showToast("File CSV transaksi berhasil diunduh.");
  };

  const handleExportJson = () => {
    const json = ngkosService.exportTransactionsJson(transactions);
    const suffix = dateMode === "month" ? activeMonth : "rentang";
    downloadTextFile(
      `ngkos-transaksi-${suffix}.json`,
      json,
      "application/json;charset=utf-8;"
    );
    showToast("File JSON transaksi berhasil diunduh.");
  };

  const handleDeleteConfirm = async () => {
    if (!deletingTx) return;
    try {
      setIsDeleting(true);
      await ngkosService.deleteTransaction(deletingTx.id);
      setDeletingTx(null);
      notifyDataChanged();
      showToast("Transaksi dihapus.");
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal menghapus transaksi.",
        "danger"
      );
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {/* Toolbar Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted">
          {dateMode === "month"
            ? `Menampilkan transaksi ${formatMonthLabel(activeMonth)}`
            : "Menampilkan transaksi berdasarkan rentang tanggal"}
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            isDisabled={transactions.length === 0}
            onPress={handleExportCsv}
          >
            <Download className="size-3.5" />
            <span>Ekspor CSV</span>
          </Button>
          <Button
            variant="secondary"
            size="sm"
            isDisabled={transactions.length === 0}
            onPress={handleExportJson}
          >
            <Download className="size-3.5" />
            <span>Ekspor JSON</span>
          </Button>
          <Button
            variant="primary"
            size="sm"
            onPress={() =>
              navigate("/transactions/new", {
                state: { from: "/transactions" },
              })
            }
          >
            <Plus className="size-4" />
            <span>Tambah Transaksi</span>
          </Button>
        </div>
      </div>

      {/* Filters Card */}
      <Card>
        <Card.Content className="gap-4">
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-5">
            <SearchField
              aria-label="Cari transaksi"
              value={search}
              onChange={setSearch}
              className="lg:col-span-2"
            >
              <SearchField.Group>
                <SearchField.SearchIcon />
                <SearchField.Input placeholder="Cari catatan, akun, atau kategori..." />
                <SearchField.ClearButton />
              </SearchField.Group>
            </SearchField>

            <FormSelect
              ariaLabel="Filter tipe transaksi"
              value={typeFilter}
              onChange={(val) => setTypeFilter(val as TransactionType | "all")}
              options={TYPE_FILTER_OPTIONS}
            />

            <FormSelect
              ariaLabel="Filter akun"
              value={accountFilter || "__all__"}
              onChange={(val) =>
                setAccountFilter(val === "__all__" ? "" : val)
              }
              options={accountOptions}
            />

            <FormSelect
              ariaLabel="Filter kategori"
              value={categoryFilter || "__all__"}
              onChange={(val) =>
                setCategoryFilter(val === "__all__" ? "" : val)
              }
              options={categoryOptions}
            />
          </div>

          <Separator />

          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-3">
              <Tabs
                selectedKey={dateMode}
                onSelectionChange={(key) =>
                  setDateMode(String(key) as "month" | "range")
                }
              >
                <Tabs.ListContainer>
                  <Tabs.List aria-label="Mode periode transaksi">
                    <Tabs.Tab id="month">
                      Bulan Aktif
                      <Tabs.Indicator />
                    </Tabs.Tab>
                    <Tabs.Tab id="range">
                      Rentang Tanggal
                      <Tabs.Indicator />
                    </Tabs.Tab>
                  </Tabs.List>
                </Tabs.ListContainer>
              </Tabs>

              {dateMode === "range" && (
                <div className="flex flex-wrap items-center gap-2">
                  <TextField
                    aria-label="Dari tanggal"
                    type="date"
                    value={dateFrom}
                    onChange={setDateFrom}
                  >
                    <Input />
                  </TextField>
                  <span className="text-xs text-muted">s/d</span>
                  <TextField
                    aria-label="Sampai tanggal"
                    type="date"
                    value={dateTo}
                    onChange={setDateTo}
                  >
                    <Input />
                  </TextField>
                </div>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-4 font-mono-num text-xs">
              <span className="text-muted">
                {transactions.length} transaksi
              </span>
              <span className="font-medium text-success">
                Masuk: {formatRupiah(totals.income)}
              </span>
              <span className="font-medium text-danger">
                Keluar: {formatRupiah(totals.expense)}
              </span>
            </div>
          </div>
        </Card.Content>
      </Card>

      {/* Transactions List / Table */}
      {isLoading ? (
        <Skeleton className="h-64 rounded-3xl" />
      ) : transactions.length === 0 ? (
        <Card>
          <Card.Content>
            <EmptyState className="py-10">
              <p className="text-sm font-medium text-foreground">
                Belum ada transaksi yang cocok
              </p>
              <p className="text-xs text-muted">
                Ubah filter atau catat transaksi pertama pada periode ini.
              </p>
            </EmptyState>
          </Card.Content>
        </Card>
      ) : (
        <>
          {/* Desktop Table */}
          <div className="hidden md:block">
            <Table>
              <Table.ScrollContainer>
                <Table.Content
                  aria-label="Daftar transaksi"
                  className="min-w-[700px]"
                >
                  <Table.Header>
                    <Table.Column>Tanggal</Table.Column>
                    <Table.Column isRowHeader>Catatan</Table.Column>
                    <Table.Column>Kategori / Rute</Table.Column>
                    <Table.Column>Akun</Table.Column>
                    <Table.Column className="text-right">Nominal</Table.Column>
                    <Table.Column className="text-right">Aksi</Table.Column>
                  </Table.Header>
                  <Table.Body>
                    {transactions.map((tx) => {
                      const amountColor =
                        tx.type === "income"
                          ? "text-success"
                          : tx.type === "expense"
                            ? "text-danger"
                            : "text-foreground";
                      const amountPrefix =
                        tx.type === "income"
                          ? "+"
                          : tx.type === "expense"
                            ? "-"
                            : "";

                      return (
                        <Table.Row key={tx.id}>
                          <Table.Cell className="whitespace-nowrap text-xs text-muted">
                            {formatDateId(tx.transaction_date)}
                          </Table.Cell>
                          <Table.Cell>
                            <div className="font-medium text-foreground">
                              {tx.note}
                            </div>
                            <div className="mt-0.5 flex items-center gap-1.5">
                              <span className="text-xs text-muted">
                                {TYPE_LABELS[tx.type]}
                              </span>
                              {tx.recurring_bill_name && (
                                <Chip size="sm" variant="soft" color="accent">
                                  <Chip.Label>
                                    Tagihan: {tx.recurring_bill_name}
                                  </Chip.Label>
                                </Chip>
                              )}
                            </div>
                          </Table.Cell>
                          <Table.Cell className="text-xs text-foreground">
                            {tx.type === "transfer" ? (
                              <span className="inline-flex items-center gap-1 text-muted">
                                <span>{tx.account_name}</span>
                                <ArrowRight className="size-3 text-accent" />
                                <span className="text-foreground">
                                  {tx.to_account_name}
                                </span>
                              </span>
                            ) : (
                              tx.category_name
                            )}
                          </Table.Cell>
                          <Table.Cell className="whitespace-nowrap text-xs text-muted">
                            {tx.account_name}
                          </Table.Cell>
                          <Table.Cell
                            className={`font-mono-num whitespace-nowrap text-right text-sm font-semibold ${amountColor}`}
                          >
                            {amountPrefix}
                            {formatRupiah(tx.amount)}
                          </Table.Cell>
                          <Table.Cell className="whitespace-nowrap text-right">
                            <div className="inline-flex items-center justify-end gap-1">
                              <Tooltip delay={300}>
                                <Tooltip.Trigger>
                                  <Button
                                    isIconOnly
                                    size="sm"
                                    variant="ghost"
                                    aria-label="Edit transaksi"
                                    onPress={() => {
                                      setEditingTx(tx);
                                      setModalOpen(true);
                                    }}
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
                                    aria-label="Hapus transaksi"
                                    onPress={() => setDeletingTx(tx)}
                                  >
                                    <Trash2 className="size-3.5 text-danger" />
                                  </Button>
                                </Tooltip.Trigger>
                                <Tooltip.Content>Hapus</Tooltip.Content>
                              </Tooltip>
                            </div>
                          </Table.Cell>
                        </Table.Row>
                      );
                    })}
                  </Table.Body>
                </Table.Content>
              </Table.ScrollContainer>
            </Table>
          </div>

          {/* Mobile Card List */}
          <div className="flex flex-col gap-3 md:hidden">
            {transactions.map((tx) => {
              const amountColor =
                tx.type === "income"
                  ? "text-success"
                  : tx.type === "expense"
                    ? "text-danger"
                    : "text-foreground";
              const amountPrefix =
                tx.type === "income" ? "+" : tx.type === "expense" ? "-" : "";

              return (
                <Card key={tx.id}>
                  <Card.Content className="flex-row items-start justify-between gap-3">
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-medium text-foreground">
                        {tx.note}
                      </div>
                      <div className="mt-0.5 text-xs text-muted">
                        {formatDateId(tx.transaction_date)} ·{" "}
                        {tx.type === "transfer"
                          ? `${tx.account_name} → ${tx.to_account_name}`
                          : `${tx.category_name} · ${tx.account_name}`}
                      </div>
                      {tx.recurring_bill_name && (
                        <Chip
                          size="sm"
                          variant="soft"
                          color="accent"
                          className="mt-1.5"
                        >
                          <Chip.Label>
                            Tagihan: {tx.recurring_bill_name}
                          </Chip.Label>
                        </Chip>
                      )}
                    </div>

                    <div className="flex shrink-0 flex-col items-end gap-1.5">
                      <span
                        className={`font-mono-num text-sm font-semibold ${amountColor}`}
                      >
                        {amountPrefix}
                        {formatRupiah(tx.amount)}
                      </span>
                      <div className="flex items-center gap-1">
                        <Button
                          isIconOnly
                          size="sm"
                          variant="ghost"
                          aria-label="Edit transaksi"
                          onPress={() => {
                            setEditingTx(tx);
                            setModalOpen(true);
                          }}
                        >
                          <Pencil className="size-3.5" />
                        </Button>
                        <Button
                          isIconOnly
                          size="sm"
                          variant="ghost"
                          aria-label="Hapus transaksi"
                          onPress={() => setDeletingTx(tx)}
                        >
                          <Trash2 className="size-3.5 text-danger" />
                        </Button>
                      </div>
                    </div>
                  </Card.Content>
                </Card>
              );
            })}
          </div>
        </>
      )}

      <TransactionModal
        isOpen={modalOpen}
        onOpenChange={setModalOpen}
        transaction={editingTx}
        onSaved={() => {
          notifyDataChanged();
          showToast(
            editingTx
              ? "Transaksi berhasil diperbarui."
              : "Transaksi berhasil dicatat."
          );
        }}
      />

      <ConfirmDialog
        isOpen={Boolean(deletingTx)}
        onOpenChange={(open) => {
          if (!open) setDeletingTx(null);
        }}
        title="Hapus Transaksi?"
        description={
          deletingTx
            ? `Transaksi "${deletingTx.note}" senilai ${formatRupiah(deletingTx.amount)} akan dihapus permanen dan saldo akun akan disesuaikan.`
            : ""
        }
        confirmLabel="Hapus"
        isLoading={isDeleting}
        onConfirm={handleDeleteConfirm}
      />
    </div>
  );
}
