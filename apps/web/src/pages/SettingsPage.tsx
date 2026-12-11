import { useEffect, useRef, useState, type ChangeEvent } from "react";
import { Alert, Button, Card, Surface, Tabs } from "@heroui/react";
import {
  Database,
  Download,
  Moon,
  RotateCcw,
  Sun,
  Upload,
} from "lucide-react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { SCHEMA_VERSION, STORAGE_KEY } from "../config/constants";
import { useApp } from "../context/AppContext";
import { downloadTextFile, ngkosService } from "../services/ngkosService";
import type { NgkosDatabaseSnapshot } from "../types/schema";
import { getTodayIso } from "../utils/date";

export function SettingsPage() {
  const { theme, setTheme, dataVersion, notifyDataChanged, showToast } =
    useApp();

  const [snapshot, setSnapshot] = useState<NgkosDatabaseSnapshot | null>(null);
  const [resetOpen, setResetOpen] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    let active = true;
    async function load() {
      const snap = await ngkosService.exportSnapshot();
      if (!active) return;
      setSnapshot(snap);
    }
    void load();
    return () => {
      active = false;
    };
  }, [dataVersion]);

  const handleExportBackup = async () => {
    const snap = await ngkosService.exportSnapshot();
    const filename = `ngkos-backup-${getTodayIso()}.json`;
    downloadTextFile(
      filename,
      JSON.stringify(snap, null, 2) + "\n",
      "application/json;charset=utf-8;"
    );
    showToast(`Backup berhasil diekspor ke ${filename}.`);
  };

  const handleImportFile = async (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;

    try {
      setIsBusy(true);
      const text = await file.text();
      const parsed = JSON.parse(text) as unknown;
      const imported = await ngkosService.importSnapshot(parsed);
      notifyDataChanged();
      showToast(
        `Backup dipulihkan (${imported.transactions.length} transaksi, ${imported.plans.length} rencana).`
      );
    } catch (err) {
      showToast(
        err instanceof Error
          ? err.message
          : "File JSON tidak valid atau gagal dipulihkan.",
        "danger"
      );
    } finally {
      setIsBusy(false);
    }
  };

  const handleResetConfirm = async () => {
    try {
      setIsBusy(true);
      await ngkosService.resetToSeed();
      setResetOpen(false);
      notifyDataChanged();
      showToast("Data berhasil dikembalikan ke seed awal.", "warning");
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal mereset data.",
        "danger"
      );
    } finally {
      setIsBusy(false);
    }
  };

  return (
    <div className="flex max-w-4xl flex-col gap-5">
      {/* Theme Section */}
      <Card>
        <Card.Header>
          <Card.Title>Tampilan & Tema</Card.Title>
          <Card.Description>
            Pilih mode visual bawaan HeroUI yang nyaman untuk pencatatan harian.
          </Card.Description>
        </Card.Header>
        <Card.Content>
          <Tabs
            selectedKey={theme}
            onSelectionChange={(key) => setTheme(String(key) as "light" | "dark")}
          >
            <Tabs.ListContainer>
              <Tabs.List aria-label="Pilih tema tampilan">
                <Tabs.Tab id="light">
                  <span className="inline-flex items-center gap-2">
                    <Sun className="size-4" />
                    <span>Mode Terang</span>
                  </span>
                  <Tabs.Indicator />
                </Tabs.Tab>
                <Tabs.Tab id="dark">
                  <span className="inline-flex items-center gap-2">
                    <Moon className="size-4" />
                    <span>Mode Gelap</span>
                  </span>
                  <Tabs.Indicator />
                </Tabs.Tab>
              </Tabs.List>
            </Tabs.ListContainer>
          </Tabs>
        </Card.Content>
      </Card>

      {/* Storage & Backup */}
      <Card>
        <Card.Header>
          <div className="flex items-center gap-2.5">
            <span
              aria-hidden="true"
              className="flex size-8 items-center justify-center rounded-lg bg-accent-soft text-accent-soft-foreground"
            >
              <Database className="size-4" />
            </span>
            <div>
              <Card.Title>Penyimpanan Lokal & Backup JSON</Card.Title>
              <Card.Description>
                Storage key:{" "}
                <code className="font-mono-num">{STORAGE_KEY}</code> (Skema v
                {SCHEMA_VERSION})
              </Card.Description>
            </div>
          </div>
        </Card.Header>
        <Card.Content className="gap-4">
          {snapshot && (
            <div className="grid grid-cols-2 gap-2.5 sm:grid-cols-4">
              {[
                ["Akun", snapshot.accounts.length],
                ["Kategori", snapshot.categories.length],
                ["Transaksi", snapshot.transactions.length],
                ["Anggaran", snapshot.budgets.length],
                ["Tagihan", snapshot.recurring_bills.length],
                ["Grup Plan", snapshot.plan_groups.length],
                ["Item Plan", snapshot.plans.length],
                ["Link Toko", snapshot.plan_links.length],
              ].map(([label, count]) => (
                <Surface
                  key={String(label)}
                  variant="secondary"
                  className="rounded-xl px-3.5 py-2.5"
                >
                  <div className="text-xs text-muted">{label}</div>
                  <div className="font-mono-num text-sm font-semibold text-foreground">
                    {count}
                  </div>
                </Surface>
              ))}
            </div>
          )}

          <div className="flex flex-wrap items-center gap-2.5">
            <Button
              variant="primary"
              size="sm"
              isDisabled={isBusy}
              onPress={handleExportBackup}
            >
              <Download className="size-4" />
              <span>Export Backup JSON</span>
            </Button>

            <Button
              variant="secondary"
              size="sm"
              isDisabled={isBusy}
              onPress={() => fileInputRef.current?.click()}
            >
              <Upload className="size-4" />
              <span>Import Backup JSON</span>
            </Button>

            <input
              ref={fileInputRef}
              type="file"
              accept="application/json,.json"
              onChange={handleImportFile}
              className="hidden"
            />
          </div>
        </Card.Content>
      </Card>

      {/* Danger Zone */}
      <Alert status="danger">
        <Alert.Indicator />
        <Alert.Content>
          <Alert.Title>Reset Data ke Seed Awal</Alert.Title>
          <Alert.Description>
            Menghapus seluruh transaksi, anggaran, tagihan, dan rencana
            pembelian di browser, lalu memulihkan akun default (Tunai, Rekening
            Utama, E-Wallet), kategori standar, dan grup rencana Umum.
          </Alert.Description>
          <div className="mt-3">
            <Button
              variant="danger-soft"
              size="sm"
              isDisabled={isBusy}
              onPress={() => setResetOpen(true)}
            >
              <RotateCcw className="size-4" />
              <span>Reset ke Data Seed Awal</span>
            </Button>
          </div>
        </Alert.Content>
      </Alert>

      <ConfirmDialog
        isOpen={resetOpen}
        onOpenChange={setResetOpen}
        title="Reset Semua Data?"
        description="Seluruh catatan transaksi, anggaran, tagihan, dan rencana pembelian di localStorage akan dihapus dan dikembalikan ke seed awal. Ekspor backup JSON terlebih dahulu jika ingin menyimpannya."
        confirmLabel="Ya, Reset Sekarang"
        isLoading={isBusy}
        onConfirm={handleResetConfirm}
      />
    </div>
  );
}
