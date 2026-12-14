import { DEFAULT_FALLBACK_CATEGORY_NAME } from "@/lib/constants";
import { isValidIsoDate } from "@/lib/format";
import { getRepository } from "@/lib/storage/repository-provider";
import type {
  CreatePlanGroupInput,
  CreatePlanInput,
  MarkPlanBoughtInput,
  PlanDetail,
  PlanFilter,
  PlanGroup,
  PlanGroupSummary,
  PlanLink,
  UpdatePlanGroupInput,
  UpdatePlanInput,
} from "@/lib/types";

const PRIORITY_RANK: Record<"high" | "medium" | "low", number> = {
  high: 0,
  medium: 1,
  low: 2,
};

const STATUS_RANK: Record<"planned" | "bought" | "skipped", number> = {
  planned: 0,
  bought: 1,
  skipped: 2,
};

async function getPlanDetailById(planId: number): Promise<PlanDetail> {
  const list = await planService.listPlanDetails({
    include_archived_groups: true,
  });
  const detail = list.find((item) => item.id === planId);
  if (!detail) {
    throw new Error("Gagal memuat detail rencana pembelian.");
  }
  return detail;
}

export const planService = {
  async listPlanGroups(options?: {
    includeArchived?: boolean;
  }): Promise<PlanGroup[]> {
    return getRepository().listPlanGroups(options);
  },

  async createPlanGroup(input: CreatePlanGroupInput): Promise<PlanGroup> {
    return getRepository().createPlanGroup(input);
  },

  async updatePlanGroup(
    id: number,
    input: UpdatePlanGroupInput
  ): Promise<PlanGroup> {
    return getRepository().updatePlanGroup(id, input);
  },

  async deletePlanGroup(id: number): Promise<void> {
    return getRepository().deletePlanGroup(id);
  },

  async getPlanGroupSummaries(): Promise<PlanGroupSummary[]> {
    const repo = getRepository();
    const [groups, plans] = await Promise.all([
      repo.listPlanGroups({ includeArchived: true }),
      repo.listPlans(),
    ]);

    return groups.map((group) => {
      const groupPlans = plans.filter((p) => p.group_id === group.id);
      let plannedCount = 0;
      let boughtCount = 0;
      let skippedCount = 0;
      let plannedMinTotal = 0;
      let plannedMaxTotal = 0;
      let actualSpentTotal = 0;

      for (const plan of groupPlans) {
        if (plan.status === "planned") {
          plannedCount += 1;
          plannedMinTotal += plan.min_budget;
          plannedMaxTotal += plan.max_budget ?? plan.min_budget;
        } else if (plan.status === "bought") {
          boughtCount += 1;
          actualSpentTotal += plan.actual_price ?? 0;
        } else if (plan.status === "skipped") {
          skippedCount += 1;
        }
      }

      return {
        group_id: group.id,
        group_name: group.name,
        description: group.description,
        target_month: group.target_month,
        is_archived: group.is_archived,
        sort_order: group.sort_order,
        total_items: groupPlans.length,
        planned_count: plannedCount,
        bought_count: boughtCount,
        skipped_count: skippedCount,
        planned_min_total: plannedMinTotal,
        planned_max_total: plannedMaxTotal,
        actual_spent_total: actualSpentTotal,
      };
    });
  },

  async listPlanDetails(filter: PlanFilter = {}): Promise<PlanDetail[]> {
    const repo = getRepository();
    const [plans, groups, categories, accounts, allLinks] = await Promise.all([
      repo.listPlans(),
      repo.listPlanGroups({ includeArchived: true }),
      repo.listCategories({ activeOnly: false }),
      repo.listAccounts({ activeOnly: false }),
      repo.listPlanLinks(),
    ]);

    const groupMap = new Map(groups.map((g) => [g.id, g]));
    const categoryMap = new Map(categories.map((c) => [c.id, c.name]));
    const accountMap = new Map(accounts.map((a) => [a.id, a.name]));
    const linksByPlan = new Map<number, PlanLink[]>();

    for (const link of allLinks) {
      const list = linksByPlan.get(link.plan_id) ?? [];
      list.push(link);
      linksByPlan.set(link.plan_id, list);
    }

    const searchNeedle = filter.search?.trim().toLowerCase() ?? "";

    return plans
      .filter((plan) => {
        const group =
          plan.group_id !== null ? groupMap.get(plan.group_id) : null;
        if (
          !filter.include_archived_groups &&
          group?.is_archived &&
          filter.group_id !== group.id
        ) {
          return false;
        }
        if (filter.group_id === "ungrouped") {
          if (plan.group_id !== null) return false;
        } else if (
          typeof filter.group_id === "number" &&
          plan.group_id !== filter.group_id
        ) {
          return false;
        }
        if (filter.status && plan.status !== filter.status) {
          return false;
        }
        if (filter.priority && plan.priority !== filter.priority) {
          return false;
        }
        if (searchNeedle) {
          const catName =
            plan.category_id !== null
              ? (categoryMap.get(plan.category_id) ?? "")
              : "";
          const grpName = group?.name ?? "Tanpa Grup";
          const linkText = (linksByPlan.get(plan.id) ?? [])
            .map((l) => `${l.title} ${l.url}`)
            .join(" ");
          const haystack =
            `${plan.name} ${plan.note} ${catName} ${grpName} ${linkText}`.toLowerCase();
          if (!haystack.includes(searchNeedle)) return false;
        }
        return true;
      })
      .map((plan) => {
        const links = linksByPlan.get(plan.id) ?? [];
        const primary = links.find((l) => l.is_primary) ?? links[0] ?? null;
        return {
          ...plan,
          group_name:
            plan.group_id !== null
              ? (groupMap.get(plan.group_id)?.name ?? null)
              : null,
          category_name:
            plan.category_id !== null
              ? (categoryMap.get(plan.category_id) ?? null)
              : null,
          account_name:
            plan.account_id !== null
              ? (accountMap.get(plan.account_id) ?? null)
              : null,
          link_count: links.length,
          primary_link: primary ? primary.url : null,
          links,
        };
      })
      .sort((a, b) => {
        if (a.status !== b.status) {
          return STATUS_RANK[a.status] - STATUS_RANK[b.status];
        }
        if (a.priority !== b.priority) {
          return PRIORITY_RANK[a.priority] - PRIORITY_RANK[b.priority];
        }
        if (a.target_date !== b.target_date) {
          if (a.target_date === null) return 1;
          if (b.target_date === null) return -1;
          return a.target_date.localeCompare(b.target_date);
        }
        return b.id - a.id;
      });
  },

  async createPlan(input: CreatePlanInput): Promise<PlanDetail> {
    const created = await getRepository().createPlan(input);
    return getPlanDetailById(created.id);
  },

  async updatePlan(id: number, input: UpdatePlanInput): Promise<PlanDetail> {
    await getRepository().updatePlan(id, input);
    return getPlanDetailById(id);
  },

  async deletePlan(id: number): Promise<void> {
    return getRepository().deletePlan(id);
  },

  async markPlanBought(
    planId: number,
    input: MarkPlanBoughtInput
  ): Promise<PlanDetail> {
    const repo = getRepository();
    const plan = await repo.getPlanById(planId);
    if (!plan) {
      throw new Error("Rencana pembelian tidak ditemukan.");
    }
    if (!Number.isInteger(input.actual_price) || input.actual_price <= 0) {
      throw new Error("Harga aktual pembelian harus lebih dari 0.");
    }
    if (!isValidIsoDate(input.purchased_at)) {
      throw new Error("Tanggal pembelian tidak valid.");
    }

    let linkedTransactionId: number | null = null;
    const chosenAccountId = input.account_id ?? plan.account_id;

    if (input.record_transaction) {
      if (chosenAccountId === null) {
        throw new Error(
          "Pilih akun sumber untuk mencatat transaksi pengeluaran."
        );
      }

      let resolvedCategoryId = input.category_id ?? plan.category_id;
      const expenseCategories = await repo.listCategories({
        type: "expense",
        activeOnly: false,
      });

      if (resolvedCategoryId !== null) {
        const matched = expenseCategories.find(
          (c) => c.id === resolvedCategoryId
        );
        if (!matched) {
          resolvedCategoryId = null;
        }
      }

      if (resolvedCategoryId === null) {
        const fallback =
          expenseCategories.find(
            (c) =>
              c.name.toLowerCase() ===
              DEFAULT_FALLBACK_CATEGORY_NAME.toLowerCase()
          ) ?? expenseCategories[0];
        if (!fallback) {
          throw new Error(
            "Belum ada kategori pengeluaran untuk mencatat transaksi."
          );
        }
        resolvedCategoryId = fallback.id;
      }

      const txNote = input.note?.trim() || `Beli: ${plan.name}`;
      const tx = await repo.createTransaction({
        type: "expense",
        amount: input.actual_price,
        account_id: chosenAccountId,
        to_account_id: null,
        category_id: resolvedCategoryId,
        recurring_bill_id: null,
        note: txNote,
        transaction_date: input.purchased_at,
      });
      linkedTransactionId = tx.id;
    }

    await repo.updatePlan(planId, {
      status: "bought",
      actual_price: input.actual_price,
      purchased_at: input.purchased_at,
      account_id: chosenAccountId,
      transaction_id: linkedTransactionId,
    });

    return getPlanDetailById(planId);
  },

  async markPlanSkipped(planId: number, reason?: string): Promise<PlanDetail> {
    const plan = await getRepository().getPlanById(planId);
    if (!plan) {
      throw new Error("Rencana pembelian tidak ditemukan.");
    }
    const trimmedReason = reason?.trim() ?? "";
    const nextNote = trimmedReason
      ? plan.note
        ? `${plan.note}\n[Batal beli: ${trimmedReason}]`
        : `[Batal beli: ${trimmedReason}]`
      : plan.note;

    return this.updatePlan(planId, {
      status: "skipped",
      actual_price: null,
      purchased_at: null,
      transaction_id: null,
      note: nextNote,
    });
  },

  async reopenPlan(planId: number): Promise<PlanDetail> {
    return this.updatePlan(planId, {
      status: "planned",
      actual_price: null,
      purchased_at: null,
      transaction_id: null,
    });
  },
};
