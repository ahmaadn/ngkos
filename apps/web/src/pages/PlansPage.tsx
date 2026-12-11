import { useEffect, useMemo, useState, type FormEvent } from "react";
import {
  Button,
  Card,
  Chip,
  EmptyState,
  Input,
  Label,
  Modal,
  SearchField,
  Separator,
  Skeleton,
  Spinner,
  Surface,
  Switch,
  TextField,
  Tooltip,
} from "@heroui/react";
import {
  Archive,
  ArchiveRestore,
  Check,
  ExternalLink,
  FolderPlus,
  Pencil,
  Plus,
  RotateCcw,
  Star,
  Trash2,
  XCircle,
} from "lucide-react";
import { BuyPlanModal } from "../components/BuyPlanModal";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { FormSelect } from "../components/FormSelect";
import { PlanGroupModal } from "../components/PlanGroupModal";
import { PlanModal } from "../components/PlanModal";
import { useApp } from "../context/AppContext";
import { ngkosService } from "../services/ngkosService";
import type {
  PlanDetail,
  PlanGroupSummary,
  PlanPriority,
  PlanStatus,
} from "../types/schema";
import { formatRupiah } from "../utils/currency";
import { formatDateId, formatMonthLabel } from "../utils/date";

type GroupSelection = "all" | "ungrouped" | number;

const PRIORITY_META: Record<
  PlanPriority,
  { label: string; color: "danger" | "warning" | "default" }
> = {
  high: { label: "Tinggi", color: "danger" },
  medium: { label: "Sedang", color: "warning" },
  low: { label: "Rendah", color: "default" },
};

const STATUS_META: Record<
  PlanStatus,
  { label: string; color: "accent" | "success" | "default" }
> = {
  planned: { label: "Direncanakan", color: "accent" },
  bought: { label: "Dibeli", color: "success" },
  skipped: { label: "Batal Beli", color: "default" },
};

const STATUS_FILTER_OPTIONS = [
  { id: "all", label: "Semua Status" },
  { id: "planned", label: "Direncanakan" },
  { id: "bought", label: "Sudah Dibeli" },
  { id: "skipped", label: "Tidak Jadi Beli" },
] as const;

const PRIORITY_FILTER_OPTIONS = [
  { id: "all", label: "Semua Prioritas" },
  { id: "high", label: "Prioritas Tinggi" },
  { id: "medium", label: "Prioritas Sedang" },
  { id: "low", label: "Prioritas Rendah" },
] as const;

function formatBudgetRange(min: number, max: number | null): string {
  if (max === null || max === min) {
    return formatRupiah(min);
  }
  return `${formatRupiah(min)} – ${formatRupiah(max)}`;
}

export function PlansPage() {
  const { dataVersion, notifyDataChanged, showToast } = useApp();

  const [groupSummaries, setGroupSummaries] = useState<PlanGroupSummary[]>([]);
  const [allPlans, setAllPlans] = useState<PlanDetail[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const [selectedGroup, setSelectedGroup] = useState<GroupSelection>("all");
  const [showArchivedGroups, setShowArchivedGroups] = useState(false);
  const [statusFilter, setStatusFilter] = useState<PlanStatus | "all">("all");
  const [priorityFilter, setPriorityFilter] = useState<PlanPriority | "all">(
    "all"
  );
  const [search, setSearch] = useState("");

  // Modals
  const [groupModalOpen, setGroupModalOpen] = useState(false);
  const [editingGroup, setEditingGroup] = useState<PlanGroupSummary | null>(
    null
  );
  const [deletingGroup, setDeletingGroup] = useState<PlanGroupSummary | null>(
    null
  );

  const [planModalOpen, setPlanModalOpen] = useState(false);
  const [editingPlan, setEditingPlan] = useState<PlanDetail | null>(null);
  const [buyingPlan, setBuyingPlan] = useState<PlanDetail | null>(null);
  const [skippingPlan, setSkippingPlan] = useState<PlanDetail | null>(null);
  const [skipReason, setSkipReason] = useState("");
  const [deletingPlan, setDeletingPlan] = useState<PlanDetail | null>(null);
  const [isBusy, setIsBusy] = useState(false);

  useEffect(() => {
    let active = true;
    setIsLoading(true);

    async function load() {
      const [groups, plans] = await Promise.all([
        ngkosService.getPlanGroupSummaries(),
        ngkosService.listPlanDetails({ include_archived_groups: true }),
      ]);
      if (!active) return;
      setGroupSummaries(groups);
      setAllPlans(plans);
      setIsLoading(false);
    }

    void load();
    return () => {
      active = false;
    };
  }, [dataVersion]);

  const visibleGroups = useMemo(() => {
    return groupSummaries.filter(
      (g) => showArchivedGroups || !g.is_archived || selectedGroup === g.group_id
    );
  }, [groupSummaries, showArchivedGroups, selectedGroup]);

  const ungroupedStats = useMemo(() => {
    const items = allPlans.filter((p) => p.group_id === null);
    let planned = 0;
    let minTotal = 0;
    let maxTotal = 0;
    let actualTotal = 0;
    for (const item of items) {
      if (item.status === "planned") {
        planned += 1;
        minTotal += item.min_budget;
        maxTotal += item.max_budget ?? item.min_budget;
      } else if (item.status === "bought") {
        actualTotal += item.actual_price ?? 0;
      }
    }
    return {
      count: items.length,
      planned,
      minTotal,
      maxTotal,
      actualTotal,
    };
  }, [allPlans]);

  const allActiveOverview = useMemo(() => {
    const archivedGroupIds = new Set(
      groupSummaries.filter((g) => g.is_archived).map((g) => g.group_id)
    );
    const items = allPlans.filter(
      (p) => p.group_id === null || !archivedGroupIds.has(p.group_id)
    );
    let planned = 0;
    let bought = 0;
    let minTotal = 0;
    let maxTotal = 0;
    let actualTotal = 0;
    for (const item of items) {
      if (item.status === "planned") {
        planned += 1;
        minTotal += item.min_budget;
        maxTotal += item.max_budget ?? item.min_budget;
      } else if (item.status === "bought") {
        bought += 1;
        actualTotal += item.actual_price ?? 0;
      }
    }
    return {
      total: items.length,
      planned,
      bought,
      minTotal,
      maxTotal,
      actualTotal,
    };
  }, [allPlans, groupSummaries]);

  const filteredPlans = useMemo(() => {
    const archivedGroupIds = new Set(
      groupSummaries.filter((g) => g.is_archived).map((g) => g.group_id)
    );
    const needle = search.trim().toLowerCase();

    return allPlans.filter((plan) => {
      if (selectedGroup === "all") {
        if (
          !showArchivedGroups &&
          plan.group_id !== null &&
          archivedGroupIds.has(plan.group_id)
        ) {
          return false;
        }
      } else if (selectedGroup === "ungrouped") {
        if (plan.group_id !== null) return false;
      } else if (plan.group_id !== selectedGroup) {
        return false;
      }

      if (statusFilter !== "all" && plan.status !== statusFilter) {
        return false;
      }
      if (priorityFilter !== "all" && plan.priority !== priorityFilter) {
        return false;
      }
      if (needle) {
        const linkText = plan.links.map((l) => `${l.title} ${l.url}`).join(" ");
        const haystack =
          `${plan.name} ${plan.note} ${plan.group_name ?? ""} ${plan.category_name ?? ""} ${linkText}`.toLowerCase();
        if (!haystack.includes(needle)) return false;
      }
      return true;
    });
  }, [
    allPlans,
    groupSummaries,
    selectedGroup,
    showArchivedGroups,
    statusFilter,
    priorityFilter,
    search,
  ]);

  const activeGroupObj =
    typeof selectedGroup === "number"
      ? (groupSummaries.find((g) => g.group_id === selectedGroup) ?? null)
      : null;

  const handleToggleArchiveGroup = async (group: PlanGroupSummary) => {
    try {
      await ngkosService.updatePlanGroup(group.group_id, {
        is_archived: !group.is_archived,
      });
      notifyDataChanged();
      showToast(
        group.is_archived
          ? `Grup "${group.group_name}" dipulihkan dari arsip.`
          : `Grup "${group.group_name}" diarsipkan.`
      );
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal mengubah arsip grup.",
        "danger"
      );
    }
  };

  const handleDeleteGroup = async () => {
    if (!deletingGroup) return;
    try {
      setIsBusy(true);
      await ngkosService.deletePlanGroup(deletingGroup.group_id);
      if (selectedGroup === deletingGroup.group_id) {
        setSelectedGroup("all");
      }
      setDeletingGroup(null);
      notifyDataChanged();
      showToast(
        "Grup rencana dihapus. Item di dalamnya pindah ke Tanpa Grup."
      );
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal menghapus grup.",
        "danger"
      );
    } finally {
      setIsBusy(false);
    }
  };

  const handleConfirmSkip = async (e: FormEvent) => {
    e.preventDefault();
    if (!skippingPlan) return;
    try {
      setIsBusy(true);
      await ngkosService.markPlanSkipped(skippingPlan.id, skipReason);
      setSkippingPlan(null);
      setSkipReason("");
      notifyDataChanged();
      showToast("Item ditandai tidak jadi dibeli.");
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal memperbarui status.",
        "danger"
      );
    } finally {
      setIsBusy(false);
    }
  };

  const handleReopenPlan = async (plan: PlanDetail) => {
    try {
      await ngkosService.reopenPlan(plan.id);
      notifyDataChanged();
      showToast(`"${plan.name}" dikembalikan ke status direncanakan.`);
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal mengembalikan status.",
        "danger"
      );
    }
  };

  const handleDeletePlan = async () => {
    if (!deletingPlan) return;
    try {
      setIsBusy(true);
      await ngkosService.deletePlan(deletingPlan.id);
      setDeletingPlan(null);
      notifyDataChanged();
      showToast("Rencana pembelian dihapus.");
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal menghapus rencana.",
        "danger"
      );
    } finally {
      setIsBusy(false);
    }
  };

  return (
    <div className="flex flex-col gap-5">
      {/* Header Toolbar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-sm text-muted">
          Kelola daftar rencana pembelian, link toko pembanding, dan realisasi
          harga beli.
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="secondary"
            size="sm"
            onPress={() => {
              setEditingGroup(null);
              setGroupModalOpen(true);
            }}
          >
            <FolderPlus className="size-4" />
            <span>Grup Baru</span>
          </Button>
          <Button
            variant="primary"
            size="sm"
            onPress={() => {
              setEditingPlan(null);
              setPlanModalOpen(true);
            }}
          >
            <Plus className="size-4" />
            <span>Tambah Rencana</span>
          </Button>
        </div>
      </div>

      {/* Main Split: Plan Groups + Plan Items */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Groups Sidebar */}
        <aside className="flex flex-col gap-3 lg:col-span-4 xl:col-span-3">
          <Card>
            <Card.Header className="flex-row items-center justify-between pb-2">
              <Card.Title className="text-sm">Grup Rencana</Card.Title>
              <Switch
                size="sm"
                isSelected={showArchivedGroups}
                onChange={setShowArchivedGroups}
              >
                <Switch.Control>
                  <Switch.Thumb />
                </Switch.Control>
                <Label className="text-xs text-muted">Arsip</Label>
              </Switch>
            </Card.Header>

            <Card.Content className="gap-2.5 pt-0">
              {/* All Groups Option */}
              <button
                type="button"
                onClick={() => setSelectedGroup("all")}
                className={`flex flex-col gap-1 rounded-xl border p-3 text-left transition-colors ${
                  selectedGroup === "all"
                    ? "border-accent bg-accent-soft"
                    : "border-border bg-surface-secondary hover:border-accent/40"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-foreground">
                    Semua Grup
                  </span>
                  <span className="font-mono-num text-xs text-muted">
                    {allActiveOverview.planned} aktif
                  </span>
                </div>
                <div className="font-mono-num text-xs text-accent-soft-foreground">
                  Est:{" "}
                  {formatBudgetRange(
                    allActiveOverview.minTotal,
                    allActiveOverview.maxTotal
                  )}
                </div>
                {allActiveOverview.bought > 0 && (
                  <div className="font-mono-num text-xs text-success">
                    Realisasi ({allActiveOverview.bought}):{" "}
                    {formatRupiah(allActiveOverview.actualTotal)}
                  </div>
                )}
              </button>

              {/* Individual Groups */}
              {visibleGroups.map((group) => {
                const isSelected = selectedGroup === group.group_id;
                return (
                  <div
                    key={group.group_id}
                    className={`rounded-xl border p-3 transition-colors ${
                      isSelected
                        ? "border-accent bg-accent-soft"
                        : "border-border bg-surface-secondary hover:border-accent/40"
                    } ${group.is_archived ? "opacity-70" : ""}`}
                  >
                    <button
                      type="button"
                      onClick={() => setSelectedGroup(group.group_id)}
                      className="flex w-full flex-col gap-1 text-left"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="truncate text-sm font-semibold text-foreground">
                          {group.group_name}
                        </span>
                        <span className="font-mono-num shrink-0 text-xs text-muted">
                          {group.planned_count}/{group.total_items}
                        </span>
                      </div>

                      {group.description && (
                        <p className="line-clamp-1 text-xs text-muted">
                          {group.description}
                        </p>
                      )}

                      <div className="flex flex-wrap items-center gap-1.5 pt-0.5">
                        {group.target_month && (
                          <Chip size="sm" variant="soft" color="default">
                            <Chip.Label>
                              {formatMonthLabel(group.target_month)}
                            </Chip.Label>
                          </Chip>
                        )}
                        {group.is_archived && (
                          <Chip size="sm" variant="soft" color="warning">
                            <Chip.Label>Arsip</Chip.Label>
                          </Chip>
                        )}
                      </div>

                      <div className="font-mono-num mt-1 text-xs text-accent-soft-foreground">
                        Est:{" "}
                        {formatBudgetRange(
                          group.planned_min_total,
                          group.planned_max_total
                        )}
                      </div>
                      {group.bought_count > 0 && (
                        <div className="font-mono-num text-xs text-success">
                          Dibeli ({group.bought_count}):{" "}
                          {formatRupiah(group.actual_spent_total)}
                        </div>
                      )}
                    </button>

                    <Separator className="my-2" />

                    <div className="flex items-center justify-end gap-1">
                      <Button
                        isIconOnly
                        size="sm"
                        variant="ghost"
                        aria-label="Edit grup"
                        onPress={() => {
                          setEditingGroup(group);
                          setGroupModalOpen(true);
                        }}
                      >
                        <Pencil className="size-3.5" />
                      </Button>
                      <Button
                        isIconOnly
                        size="sm"
                        variant="ghost"
                        aria-label={
                          group.is_archived ? "Pulihkan grup" : "Arsipkan grup"
                        }
                        onPress={() => handleToggleArchiveGroup(group)}
                      >
                        {group.is_archived ? (
                          <ArchiveRestore className="size-3.5 text-accent-soft-foreground" />
                        ) : (
                          <Archive className="size-3.5" />
                        )}
                      </Button>
                      <Button
                        isIconOnly
                        size="sm"
                        variant="ghost"
                        aria-label="Hapus grup"
                        onPress={() => setDeletingGroup(group)}
                      >
                        <Trash2 className="size-3.5 text-danger" />
                      </Button>
                    </div>
                  </div>
                );
              })}

              {/* Ungrouped Bucket */}
              {(ungroupedStats.count > 0 || selectedGroup === "ungrouped") && (
                <button
                  type="button"
                  onClick={() => setSelectedGroup("ungrouped")}
                  className={`flex flex-col gap-1 rounded-xl border p-3 text-left transition-colors ${
                    selectedGroup === "ungrouped"
                      ? "border-accent bg-accent-soft"
                      : "border-border bg-surface-secondary hover:border-accent/40"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-sm font-semibold text-foreground">
                      Tanpa Grup
                    </span>
                    <span className="font-mono-num text-xs text-muted">
                      {ungroupedStats.planned}/{ungroupedStats.count}
                    </span>
                  </div>
                  <div className="font-mono-num text-xs text-accent-soft-foreground">
                    Est:{" "}
                    {formatBudgetRange(
                      ungroupedStats.minTotal,
                      ungroupedStats.maxTotal
                    )}
                  </div>
                </button>
              )}
            </Card.Content>
          </Card>
        </aside>

        {/* Right Panel: Filters + Plan Cards */}
        <section className="flex flex-col gap-4 lg:col-span-8 xl:col-span-9">
          {activeGroupObj && (
            <Card>
              <Card.Content className="flex-row flex-wrap items-center justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="text-base font-semibold text-foreground">
                      {activeGroupObj.group_name}
                    </h2>
                    {activeGroupObj.target_month && (
                      <Chip size="sm" variant="soft" color="accent">
                        <Chip.Label>
                          Target {formatMonthLabel(activeGroupObj.target_month)}
                        </Chip.Label>
                      </Chip>
                    )}
                  </div>
                  {activeGroupObj.description && (
                    <p className="mt-0.5 text-xs text-muted">
                      {activeGroupObj.description}
                    </p>
                  )}
                </div>

                <div className="flex flex-wrap items-center gap-4 font-mono-num text-xs">
                  <div>
                    <div className="text-muted">
                      Direncanakan ({activeGroupObj.planned_count})
                    </div>
                    <div className="font-semibold text-accent-soft-foreground">
                      {formatBudgetRange(
                        activeGroupObj.planned_min_total,
                        activeGroupObj.planned_max_total
                      )}
                    </div>
                  </div>
                  <div>
                    <div className="text-muted">
                      Dibeli ({activeGroupObj.bought_count})
                    </div>
                    <div className="font-semibold text-success">
                      {formatRupiah(activeGroupObj.actual_spent_total)}
                    </div>
                  </div>
                </div>
              </Card.Content>
            </Card>
          )}

          {/* Filter Strip */}
          <Card>
            <Card.Content className="grid grid-cols-1 gap-3 sm:grid-cols-4">
              <SearchField
                aria-label="Cari rencana pembelian"
                value={search}
                onChange={setSearch}
                className="sm:col-span-2"
              >
                <SearchField.Group>
                  <SearchField.SearchIcon />
                  <SearchField.Input placeholder="Cari nama item, toko, atau catatan..." />
                  <SearchField.ClearButton />
                </SearchField.Group>
              </SearchField>

              <FormSelect
                ariaLabel="Filter status rencana"
                value={statusFilter}
                onChange={(val) => setStatusFilter(val as PlanStatus | "all")}
                options={STATUS_FILTER_OPTIONS}
              />

              <FormSelect
                ariaLabel="Filter prioritas rencana"
                value={priorityFilter}
                onChange={(val) =>
                  setPriorityFilter(val as PlanPriority | "all")
                }
                options={PRIORITY_FILTER_OPTIONS}
              />
            </Card.Content>
          </Card>

          {/* Plan Items */}
          {isLoading ? (
            <div className="flex flex-col gap-3">
              <Skeleton className="h-36 rounded-3xl" />
              <Skeleton className="h-36 rounded-3xl" />
            </div>
          ) : filteredPlans.length === 0 ? (
            <Card>
              <Card.Content>
                <EmptyState className="gap-3 py-10">
                  <p className="text-sm font-medium text-foreground">
                    Belum ada item rencana pembelian
                  </p>
                  <p className="max-w-md text-xs text-muted">
                    Tambahkan barang atau kebutuhan yang ingin dibeli lengkap
                    dengan rentang budget dan link toko pembanding.
                  </p>
                  <Button
                    variant="primary"
                    size="sm"
                    onPress={() => {
                      setEditingPlan(null);
                      setPlanModalOpen(true);
                    }}
                  >
                    <Plus className="size-4" />
                    <span>Tambah Rencana Pertama</span>
                  </Button>
                </EmptyState>
              </Card.Content>
            </Card>
          ) : (
            <div className="flex flex-col gap-3">
              {filteredPlans.map((plan) => {
                const statusInfo = STATUS_META[plan.status];
                const priorityInfo = PRIORITY_META[plan.priority];

                return (
                  <Card
                    key={plan.id}
                    className={
                      plan.status === "skipped" ? "opacity-70" : undefined
                    }
                  >
                    <Card.Content className="gap-3">
                      {/* Top Row */}
                      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <h3
                              className={`text-base font-semibold text-foreground ${
                                plan.status === "skipped" ? "line-through" : ""
                              }`}
                            >
                              {plan.name}
                            </h3>
                            {plan.quantity > 1 && (
                              <Chip size="sm" variant="secondary">
                                <Chip.Label className="font-mono-num">
                                  x{plan.quantity}
                                </Chip.Label>
                              </Chip>
                            )}
                            <Chip
                              size="sm"
                              variant="soft"
                              color={statusInfo.color}
                            >
                              <Chip.Label>{statusInfo.label}</Chip.Label>
                            </Chip>
                            <Chip
                              size="sm"
                              variant="soft"
                              color={priorityInfo.color}
                            >
                              <Chip.Label>
                                Prioritas {priorityInfo.label}
                              </Chip.Label>
                            </Chip>
                          </div>

                          <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted">
                            <span>
                              Grup:{" "}
                              <span className="text-foreground">
                                {plan.group_name ?? "Tanpa Grup"}
                              </span>
                            </span>
                            {plan.category_name && (
                              <span>Kategori: {plan.category_name}</span>
                            )}
                            {plan.account_name && (
                              <span>Akun: {plan.account_name}</span>
                            )}
                            {plan.target_date && (
                              <span>
                                Target: {formatDateId(plan.target_date)}
                              </span>
                            )}
                          </div>
                        </div>

                        {/* Budget / Realization Block */}
                        <div className="shrink-0 sm:text-right">
                          {plan.status === "bought" ? (
                            <div>
                              <div className="text-xs text-muted">
                                Harga Beli Aktual
                              </div>
                              <div className="font-mono-num text-base font-semibold text-success">
                                {plan.actual_price !== null
                                  ? formatRupiah(plan.actual_price)
                                  : "—"}
                              </div>
                              <div className="text-xs text-muted">
                                {plan.purchased_at
                                  ? `Dibeli ${formatDateId(plan.purchased_at)}`
                                  : ""}
                                {plan.transaction_id !== null &&
                                  " · Tercatat di Transaksi"}
                              </div>
                            </div>
                          ) : (
                            <div>
                              <div className="text-xs text-muted">
                                Estimasi Budget
                              </div>
                              <div
                                className={`font-mono-num text-base font-semibold ${
                                  plan.status === "skipped"
                                    ? "text-muted line-through"
                                    : "text-accent-soft-foreground"
                                }`}
                              >
                                {formatBudgetRange(
                                  plan.min_budget,
                                  plan.max_budget
                                )}
                              </div>
                            </div>
                          )}
                        </div>
                      </div>

                      {plan.note && (
                        <Surface
                          variant="secondary"
                          className="rounded-xl px-3.5 py-2.5 text-xs whitespace-pre-line text-muted"
                        >
                          {plan.note}
                        </Surface>
                      )}

                      {/* Purchase Links */}
                      {plan.links.length > 0 && (
                        <div className="flex flex-wrap gap-2">
                          {plan.links.map((link) => (
                            <a
                              key={link.id}
                              href={link.url}
                              target="_blank"
                              rel="noopener noreferrer"
                              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs transition-colors ${
                                link.is_primary
                                  ? "border-accent/40 bg-accent-soft text-accent-soft-foreground-soft-foreground"
                                  : "border-border bg-surface-secondary text-foreground hover:border-accent/40"
                              }`}
                            >
                              {link.is_primary && (
                                <Star className="size-3 fill-current" />
                              )}
                              <span className="font-medium">
                                {link.title || "Link Toko"}
                              </span>
                              {link.listed_price !== null && (
                                <span className="font-mono-num text-xs opacity-85">
                                  · {formatRupiah(link.listed_price)}
                                </span>
                              )}
                              <ExternalLink className="size-3 opacity-70" />
                            </a>
                          ))}
                        </div>
                      )}

                      <Separator />

                      {/* Decision & CRUD Actions */}
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-2">
                          {plan.status === "planned" ? (
                            <>
                              <Button
                                variant="primary"
                                size="sm"
                                onPress={() => setBuyingPlan(plan)}
                              >
                                <Check className="size-3.5" />
                                <span>Tandai Dibeli</span>
                              </Button>
                              <Button
                                variant="secondary"
                                size="sm"
                                onPress={() => {
                                  setSkipReason("");
                                  setSkippingPlan(plan);
                                }}
                              >
                                <XCircle className="size-3.5" />
                                <span>Tidak Jadi Beli</span>
                              </Button>
                            </>
                          ) : (
                            <Button
                              variant="secondary"
                              size="sm"
                              onPress={() => handleReopenPlan(plan)}
                            >
                              <RotateCcw className="size-3.5" />
                              <span>Kembalikan ke Planned</span>
                            </Button>
                          )}
                        </div>

                        <div className="flex items-center gap-1">
                          <Tooltip delay={300}>
                            <Tooltip.Trigger>
                              <Button
                                isIconOnly
                                size="sm"
                                variant="ghost"
                                aria-label="Edit rencana"
                                onPress={() => {
                                  setEditingPlan(plan);
                                  setPlanModalOpen(true);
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
                                aria-label="Hapus rencana"
                                onPress={() => setDeletingPlan(plan)}
                              >
                                <Trash2 className="size-3.5 text-danger" />
                              </Button>
                            </Tooltip.Trigger>
                            <Tooltip.Content>Hapus</Tooltip.Content>
                          </Tooltip>
                        </div>
                      </div>
                    </Card.Content>
                  </Card>
                );
              })}
            </div>
          )}
        </section>
      </div>

      {/* Modals */}
      <PlanGroupModal
        isOpen={groupModalOpen}
        onOpenChange={(open) => {
          setGroupModalOpen(open);
          if (!open) setEditingGroup(null);
        }}
        group={editingGroup}
        onSaved={() => {
          notifyDataChanged();
          showToast(
            editingGroup
              ? "Grup rencana diperbarui."
              : "Grup rencana baru dibuat."
          );
        }}
      />

      <PlanModal
        isOpen={planModalOpen}
        onOpenChange={(open) => {
          setPlanModalOpen(open);
          if (!open) setEditingPlan(null);
        }}
        plan={editingPlan}
        defaultGroupId={typeof selectedGroup === "number" ? selectedGroup : null}
        onSaved={() => {
          notifyDataChanged();
          showToast(
            editingPlan
              ? "Rencana pembelian diperbarui."
              : "Rencana pembelian ditambahkan."
          );
        }}
      />

      <BuyPlanModal
        isOpen={Boolean(buyingPlan)}
        onOpenChange={(open) => {
          if (!open) setBuyingPlan(null);
        }}
        plan={buyingPlan}
        onBought={() => {
          notifyDataChanged();
          showToast("Rencana berhasil ditandai sudah dibeli.");
        }}
      />

      {/* Skip Plan Modal */}
      <Modal.Backdrop
        isOpen={Boolean(skippingPlan)}
        onOpenChange={(open) => {
          if (!open) setSkippingPlan(null);
        }}
        variant="blur"
        isDismissable={!isBusy}
      >
        <Modal.Container size="sm" placement="center">
          <Modal.Dialog>
            <Modal.CloseTrigger />
            <Modal.Header>
              <Modal.Heading>Tidak Jadi Beli?</Modal.Heading>
            </Modal.Header>
            <form onSubmit={handleConfirmSkip}>
              <Modal.Body className="flex flex-col gap-3">
                <p className="text-sm text-muted">
                  Item{" "}
                  <span className="font-medium text-foreground">
                    &ldquo;{skippingPlan?.name}&rdquo;
                  </span>{" "}
                  akan dipindahkan ke status <strong>Batal Beli</strong> dan
                  tidak lagi dihitung dalam estimasi kebutuhan dana.
                </p>
                <TextField
                  fullWidth
                  name="skipReason"
                  value={skipReason}
                  onChange={setSkipReason}
                >
                  <Label>Alasan (Opsional)</Label>
                  <Input
                    autoFocus
                    placeholder="cth: Sudah tidak butuh / cari alternatif"
                  />
                </TextField>
              </Modal.Body>
              <Modal.Footer className="mt-4">
                <Button
                  type="button"
                  variant="tertiary"
                  size="sm"
                  isDisabled={isBusy}
                  onPress={() => setSkippingPlan(null)}
                >
                  Batal
                </Button>
                <Button
                  type="submit"
                  variant="primary"
                  size="sm"
                  isDisabled={isBusy}
                >
                  {isBusy ? (
                    <>
                      <Spinner color="current" size="sm" />
                      <span>Menyimpan...</span>
                    </>
                  ) : (
                    "Konfirmasi Batal Beli"
                  )}
                </Button>
              </Modal.Footer>
            </form>
          </Modal.Dialog>
        </Modal.Container>
      </Modal.Backdrop>

      <ConfirmDialog
        isOpen={Boolean(deletingPlan)}
        onOpenChange={(open) => {
          if (!open) setDeletingPlan(null);
        }}
        title="Hapus Rencana Pembelian?"
        description={
          deletingPlan
            ? `Item "${deletingPlan.name}" beserta seluruh link tokonya akan dihapus permanen.`
            : ""
        }
        confirmLabel="Hapus"
        isLoading={isBusy}
        onConfirm={handleDeletePlan}
      />

      <ConfirmDialog
        isOpen={Boolean(deletingGroup)}
        onOpenChange={(open) => {
          if (!open) setDeletingGroup(null);
        }}
        title="Hapus Grup Rencana?"
        description={
          deletingGroup
            ? `Grup "${deletingGroup.group_name}" akan dihapus. Rencana di dalamnya tetap aman dan dipindahkan ke "Tanpa Grup".`
            : ""
        }
        confirmLabel="Hapus Grup"
        isLoading={isBusy}
        onConfirm={handleDeleteGroup}
      />
    </div>
  );
}
