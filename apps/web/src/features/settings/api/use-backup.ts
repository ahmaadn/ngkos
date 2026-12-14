import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { backupService } from "@/features/settings/api/backup-service";
import { useAppStore } from "@/lib/app-store";
import { queryKeys } from "@/lib/query-keys";

export function useBackupSnapshot() {
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useQuery({
    queryKey: queryKeys.backup.snapshot(activeBookId),
    queryFn: () => backupService.exportSnapshot(),
  });
}

export function useImportSnapshot() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: (raw: unknown) => backupService.importSnapshot(raw),
    onSuccess: async () => {
      await qc.invalidateQueries({
        queryKey: queryKeys.bookScope(activeBookId),
      });
    },
  });
}

export function useResetToSeed() {
  const qc = useQueryClient();
  const activeBookId = useAppStore((s) => s.activeBookId);

  return useMutation({
    mutationFn: () => backupService.resetToSeed(),
    onSuccess: async () => {
      await qc.invalidateQueries({
        queryKey: queryKeys.bookScope(activeBookId),
      });
    },
  });
}
