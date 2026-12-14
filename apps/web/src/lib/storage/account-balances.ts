import { getRepository } from "@/lib/storage/repository-provider";
import type { AccountBalance } from "@/lib/types";

/**
 * Compute current balances for accounts from their initial balance and transactions.
 */
export async function fetchAccountBalances(options?: {
  includeInactive?: boolean;
}): Promise<AccountBalance[]> {
  const repo = getRepository();
  const [accounts, transactions] = await Promise.all([
    repo.listAccounts({ activeOnly: !options?.includeInactive }),
    repo.listTransactions(),
  ]);

  const deltaMap = new Map<number, number>();
  for (const tx of transactions) {
    if (tx.type === "income") {
      deltaMap.set(
        tx.account_id,
        (deltaMap.get(tx.account_id) ?? 0) + tx.amount
      );
    } else if (tx.type === "expense") {
      deltaMap.set(
        tx.account_id,
        (deltaMap.get(tx.account_id) ?? 0) - tx.amount
      );
    } else if (tx.type === "transfer") {
      deltaMap.set(
        tx.account_id,
        (deltaMap.get(tx.account_id) ?? 0) - tx.amount
      );
      if (tx.to_account_id !== null) {
        deltaMap.set(
          tx.to_account_id,
          (deltaMap.get(tx.to_account_id) ?? 0) + tx.amount
        );
      }
    }
  }

  return accounts.map((acc) => ({
    id: acc.id,
    name: acc.name,
    type: acc.type,
    initial_balance: acc.initial_balance,
    current_balance: acc.initial_balance + (deltaMap.get(acc.id) ?? 0),
    is_active: acc.is_active,
  }));
}
