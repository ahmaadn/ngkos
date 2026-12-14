import { STORAGE_KEY } from "@/lib/constants";
import type { INgkosRepository } from "@/lib/storage/repository";
import { LocalStorageRepository } from "@/lib/storage/local-storage-repo";

let activeRepository: INgkosRepository = new LocalStorageRepository(STORAGE_KEY);

/**
 * Returns the currently active repository instance.
 * Defaults to `LocalStorageRepository` and can be swapped to an API-backed
 * `INgkosRepository` implementation via `setRepository`.
 */
export function getRepository(): INgkosRepository {
  return activeRepository;
}

/**
 * Replaces the active repository implementation (e.g., when switching to an API client).
 */
export function setRepository(repo: INgkosRepository): void {
  activeRepository = repo;
}

/**
 * Switches the active `LocalStorageRepository` to the given book storage key.
 */
export function switchBookStorage(storageKey: string): void {
  activeRepository = new LocalStorageRepository(storageKey);
}
