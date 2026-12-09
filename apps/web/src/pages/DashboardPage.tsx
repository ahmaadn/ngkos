import { useEffect, useState } from "react";
import { useNavigate } from "react-router";
import {
  Button,
  Card,
  Chip,
  EmptyState,
  Label,
  ProgressBar,
  Separator,
  Skeleton,
  Surface,
} from "@heroui/react";
import {
  ArrowDownRight,
  ArrowRight,
  ArrowUpRight,
  Banknote,
  CalendarClock,
  CheckCircle2,
  Flame,
  Landmark,
  ReceiptText,
  ShoppingBag,
  Smartphone,
  TrendingUp,
  Wallet,
} from "lucide-react";
import { KpiCard } from "../components/KpiCard";
import { PayBillModal } from "../components/PayBillModal";
import {
  ACCOUNT_TYPE_LABELS,
  BUDGET_DANGER_PERCENT,
  BUDGET_WARNING_PERCENT,
} from "../config/constants";
import { useApp } from "../context/AppContext";
import { ngkosService } from "../services/ngkosService";
import type {
  AccountType,
  DashboardSummary,
  RecurringBillStatus,
} from "../types/schema";
import { formatRupiah } from "../utils/currency";
import { formatDateId, formatMonthLabel } from "../utils/date";

const ACCOUNT_ICONS: Record<AccountType, typeof Wallet> = {
  cash: Banknote,
  bank: Landmark,
  ewallet: Smartphone,
};

export function DashboardPage() {
  const navigate = useNavigate();
  const { activeMonth, dataVersion, notifyDataChanged, showToast } = useApp();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [payingBill, setPayingBill] = useState<RecurringBillStatus | null>(
    null
  );

  useEffect(() => {
    let active = true;
    setIsLoading(true);

    async function load() {
      const data = await ngkosService.getDashboardSummary(activeMonth);
      if (!active) return;
      setSummary(data);
      setIsLoading(false);
    }

    void load();
    return () => {
      active = false;
    };
  }, [activeMonth, dataVersion]);

  if (isLoading || !summary) {
    return (
      <div className="flex flex-col gap-6">
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {Array.from({ length: 6 }).map((_, idx) => (
            <Skeleton key={idx} className="h-28 rounded-3xl" />
          ))}
        </div>
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          <Skeleton className="h-64 rounded-3xl" />
          <Skeleton className="h-64 rounded-3xl" />
        </div>
      </div>
    );
  }

  const netTone = summary.net_cashflow >= 0 ? "success" : "danger";
  const unpaidCount = summary.due_bills.filter((b) => !b.is_paid).length;

  return (
    <div className="flex flex-col gap-6">
      {/* KPI Grid */}
      <section
        aria-label="Ringkasan metrik keuangan"
        className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3"
      >
        <KpiCard
          label="Total Saldo Aktif"
          value={formatRupiah(summary.total_active_balance)}
          hint={`${summary.account_balances.length} akun aktif · Saldo awal: ${formatRupiah(summary.opening_balance)}`}
          icon={Wallet}
          tone="accent"
        />
        <KpiCard
          label="Pemasukan Bulan Ini"
          value={formatRupiah(summary.total_income)}
          hint={formatMonthLabel(summary.month)}
          icon={ArrowDownRight}
          tone="success"
        />
        <KpiCard
          label="Pengeluaran Bulan Ini"
          value={formatRupiah(summary.total_expense)}
          hint={formatMonthLabel(summary.month)}
          icon={ArrowUpRight}
          tone="danger"
        />
        <KpiCard
          label="Arus Kas Bersih"
          value={formatRupiah(summary.net_cashflow, { signed: true })}
          hint="Pemasukan dikurangi pengeluaran"
          icon={TrendingUp}
          tone={netTone}
        />
        <KpiCard
          label="Rata-rata Harian"
          value={formatRupiah(summary.daily_average_expense)}
          hint="Pengeluaran per hari pada bulan aktif"
          icon={Flame}
          tone="default"
        />
        <KpiCard
          label="Estimasi Hari Saldo Cukup"
          value={
            summary.estimated_days_remaining !== null
              ? `${summary.estimated_days_remaining} hari`
              : "—"
          }
          hint={
            summary.estimated_days_remaining !== null
              ? "Berdasarkan rata-rata pengeluaran harian"
              : "Belum cukup data pengeluaran harian"
          }
          icon={CalendarClock}
          tone={
            summary.estimated_days_remaining !== null &&
            summary.estimated_days_remaining < 7
              ? "warning"
              : "default"
          }
        />
      </section>

      {/* Account Balances */}
      <section className="flex flex-col gap-3">
        <div className="flex items-center justify-between gap-2">
          <h2 className="text-sm font-semibold text-foreground">
            Saldo per Akun
          </h2>
          <Button
            variant="ghost"
            size="sm"
            onPress={() => navigate("/master-data")}
          >
            <span>Kelola Akun</span>
            <ArrowRight className="size-3.5" />
          </Button>
        </div>

        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {summary.account_balances.map((acc) => {
            const Icon = ACCOUNT_ICONS[acc.type];
            return (
              <Card key={acc.id}>
                <Card.Content className="flex-row items-center justify-between gap-3">
                  <div className="flex min-w-0 items-center gap-3">
                    <span
                      aria-hidden="true"
                      className="flex size-10 shrink-0 items-center justify-center rounded-xl bg-default text-default-foreground"
                    >
                      <Icon className="size-4" />
                    </span>
                    <div className="min-w-0">
                      <div className="truncate text-sm font-medium text-foreground">
                        {acc.name}
                      </div>
                      <div className="text-xs text-muted">
                        {ACCOUNT_TYPE_LABELS[acc.type]}
                      </div>
                    </div>
                  </div>
                  <div
                    className={`font-mono-num shrink-0 text-sm font-semibold ${
                      acc.current_balance < 0
                        ? "text-danger"
                        : "text-foreground"
                    }`}
                  >
                    {formatRupiah(acc.current_balance)}
                  </div>
                </Card.Content>
              </Card>
            );
          })}
        </div>
      </section>

      {/* Middle Row: Expense Breakdown + Budgets */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        {/* Expense Breakdown */}
        <Card>
          <Card.Header className="flex-row items-center justify-between gap-2">
            <div>
              <Card.Title>Pengeluaran per Kategori</Card.Title>
              <Card.Description>
                Distribusi pengeluaran {formatMonthLabel(summary.month)}
              </Card.Description>
            </div>
            <Button
              variant="ghost"
              size="sm"
              onPress={() => navigate("/transactions")}
            >
              Lihat Transaksi
            </Button>
          </Card.Header>
          <Card.Content className="gap-4">
            {summary.expense_by_category.length === 0 ? (
              <EmptyState className="py-6">
                <p className="text-sm text-muted">
                  Belum ada pengeluaran tercatat pada bulan ini.
                </p>
              </EmptyState>
            ) : (
              summary.expense_by_category.map((item) => (
                <ProgressBar
                  key={item.category_name}
                  value={Math.min(100, item.percent)}
                  color="danger"
                  size="sm"
                >
                  <div className="flex items-center justify-between gap-2">
                    <Label className="text-xs font-medium">
                      {item.category_name}
                    </Label>
                    <div className="flex items-center gap-2 font-mono-num text-xs">
                      <span className="text-muted">
                        {item.percent.toFixed(1)}%
                      </span>
                      <span className="font-semibold text-danger">
                        {formatRupiah(item.amount)}
                      </span>
                    </div>
                  </div>
                  <ProgressBar.Track>
                    <ProgressBar.Fill />
                  </ProgressBar.Track>
                </ProgressBar>
              ))
            )}
          </Card.Content>
        </Card>

        {/* Monthly Budget Progress */}
        <Card>
          <Card.Header className="flex-row items-center justify-between gap-2">
            <div>
              <Card.Title>Progres Anggaran</Card.Title>
              <Card.Description>
                Batas pengeluaran {formatMonthLabel(summary.month)}
              </Card.Description>
            </div>
            <Button
              variant="ghost"
              size="sm"
              onPress={() => navigate("/budgets")}
            >
              Atur Anggaran
            </Button>
          </Card.Header>
          <Card.Content className="gap-4">
            {summary.budget_statuses.length === 0 ? (
              <EmptyState className="gap-3 py-6">
                <p className="text-sm text-muted">
                  Belum ada anggaran ditetapkan untuk bulan ini.
                </p>
                <Button
                  variant="secondary"
                  size="sm"
                  onPress={() => navigate("/budgets")}
                >
                  Buat Anggaran
                </Button>
              </EmptyState>
            ) : (
              summary.budget_statuses.map((item) => {
                const isDanger = item.usage_percent >= BUDGET_DANGER_PERCENT;
                const isWarning =
                  !isDanger && item.usage_percent >= BUDGET_WARNING_PERCENT;
                const barColor = isDanger
                  ? "danger"
                  : isWarning
                    ? "warning"
                    : "success";

                return (
                  <div key={item.budget_id} className="flex flex-col gap-1.5">
                    <ProgressBar
                      value={Math.min(100, item.usage_percent)}
                      color={barColor}
                      size="sm"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <Label className="text-xs font-medium">
                          {item.category_name}
                        </Label>
                        <span
                          className={`font-mono-num text-xs font-semibold text-${barColor}`}
                        >
                          {item.usage_percent.toFixed(1)}%
                        </span>
                      </div>
                      <ProgressBar.Track>
                        <ProgressBar.Fill />
                      </ProgressBar.Track>
                    </ProgressBar>
                    <div className="flex items-center justify-between font-mono-num text-xs text-muted">
                      <span>
                        {formatRupiah(item.spent_amount)} /{" "}
                        {formatRupiah(item.limit_amount)}
                      </span>
                      <span>
                        {item.remaining_amount >= 0
                          ? `Sisa ${formatRupiah(item.remaining_amount)}`
                          : `Lebih ${formatRupiah(Math.abs(item.remaining_amount))}`}
                      </span>
                    </div>
                  </div>
                );
              })
            )}
          </Card.Content>
        </Card>
      </section>

      {/* Bottom Row: Recurring Bills + Active Plans */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <Card.Header className="flex-row items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span
                aria-hidden="true"
                className="flex size-8 items-center justify-center rounded-lg bg-accent-soft text-accent-soft-foreground"
              >
                <ReceiptText className="size-4" />
              </span>
              <div>
                <Card.Title>Tagihan Rutin Bulan Ini</Card.Title>
                <Card.Description>
                  {unpaidCount > 0
                    ? `${unpaidCount} tagihan menunggu pembayaran`
                    : "Semua tagihan aktif sudah lunas"}
                </Card.Description>
              </div>
            </div>
            <Button
              variant="ghost"
              size="sm"
              onPress={() => navigate("/bills")}
            >
              Semua Tagihan
            </Button>
          </Card.Header>
          <Card.Content className="gap-2.5">
            {summary.due_bills.length === 0 ? (
              <EmptyState className="py-6">
                <p className="text-sm text-muted">
                  Belum ada template tagihan rutin aktif.
                </p>
              </EmptyState>
            ) : (
              summary.due_bills.map((item) => (
                <Surface
                  key={item.bill.id}
                  variant="secondary"
                  className="flex flex-wrap items-center justify-between gap-3 rounded-xl px-4 py-3"
                >
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="truncate text-sm font-medium text-foreground">
                        {item.bill.name}
                      </span>
                      <Chip
                        size="sm"
                        variant="soft"
                        color={item.is_paid ? "success" : "warning"}
                      >
                        <Chip.Label>
                          {item.is_paid
                            ? "Lunas"
                            : `Jatuh tempo tgl ${item.bill.due_day}`}
                        </Chip.Label>
                      </Chip>
                    </div>
                    <div className="mt-0.5 text-xs text-muted">
                      {item.category_name}
                      {item.is_paid && item.paid_date
                        ? ` · Dibayar ${formatDateId(item.paid_date)}`
                        : item.default_account_name
                          ? ` · Default: ${item.default_account_name}`
                          : ""}
                    </div>
                  </div>

                  <div className="flex items-center gap-3">
                    <span className="font-mono-num text-sm font-semibold text-foreground">
                      {formatRupiah(
                        item.is_paid ? item.paid_amount : item.bill.amount
                      )}
                    </span>
                    {item.is_paid ? (
                      <CheckCircle2
                        aria-label="Sudah lunas"
                        className="size-4 text-success"
                      />
                    ) : (
                      <Button
                        variant="primary"
                        size="sm"
                        onPress={() => setPayingBill(item)}
                      >
                        Bayar
                      </Button>
                    )}
                  </div>
                </Surface>
              ))
            )}
          </Card.Content>
        </Card>

        {/* Active Plans Summary */}
        <Card>
          <Card.Header>
            <div className="flex items-center gap-2.5">
              <span
                aria-hidden="true"
                className="flex size-8 items-center justify-center rounded-lg bg-accent-soft text-accent-soft-foreground"
              >
                <ShoppingBag className="size-4" />
              </span>
              <div>
                <Card.Title>Rencana Pembelian Aktif</Card.Title>
                <Card.Description>
                  Estimasi dana yang dibutuhkan
                </Card.Description>
              </div>
            </div>
          </Card.Header>
          <Card.Content className="flex-1 justify-between gap-4">
            <Surface
              variant="secondary"
              className="flex flex-col gap-3 rounded-xl p-4"
            >
              <div>
                <div className="text-xs text-muted">Item Direncanakan</div>
                <div className="font-mono-num mt-0.5 text-2xl font-semibold text-foreground">
                  {summary.active_plans.planned_count}{" "}
                  <span className="text-xs font-normal text-muted">item</span>
                </div>
              </div>
              <Separator />
              <div>
                <div className="text-xs text-muted">
                  Estimasi Budget (Min – Maks)
                </div>
                <div className="font-mono-num mt-0.5 text-sm font-semibold text-accent-soft-foreground">
                  {summary.active_plans.planned_count === 0
                    ? "Rp 0"
                    : summary.active_plans.planned_min_total ===
                        summary.active_plans.planned_max_total
                      ? formatRupiah(summary.active_plans.planned_min_total)
                      : `${formatRupiah(summary.active_plans.planned_min_total)} – ${formatRupiah(summary.active_plans.planned_max_total)}`}
                </div>
              </div>
            </Surface>

            <Button
              variant="secondary"
              fullWidth
              size="sm"
              onPress={() => navigate("/plans")}
            >
              <span>Buka Rencana Beli</span>
              <ArrowRight className="size-3.5" />
            </Button>
          </Card.Content>
        </Card>
      </section>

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
    </div>
  );
}
