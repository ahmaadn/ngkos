import { fetchAccountBalances } from "@/lib/storage/account-balances";
import { getRepository } from "@/lib/storage/repository-provider";
import type {
  Account,
  AccountBalance,
  CreateAccountInput,
  UpdateAccountInput,
} from "@/lib/types";

export const accountService = {
  async listAccounts(options?: { activeOnly?: boolean }): Promise<Account[]> {
    return getRepository().listAccounts(options);
  },

  async createAccount(input: CreateAccountInput): Promise<Account> {
    return getRepository().createAccount(input);
  },

  async updateAccount(
    id: number,
    input: UpdateAccountInput
  ): Promise<Account> {
    return getRepository().updateAccount(id, input);
  },

  async deleteAccount(id: number): Promise<void> {
    return getRepository().deleteAccount(id);
  },

  async getAccountBalances(options?: {
    includeInactive?: boolean;
  }): Promise<AccountBalance[]> {
    return fetchAccountBalances(options);
  },
};
