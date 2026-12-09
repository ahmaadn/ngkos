import { useEffect, useState, type FormEvent } from "react";
import {
  Alert,
  Button,
  Card,
  Chip,
  Description,
  Input,
  Label,
  Modal,
  Separator,
  Skeleton,
  Spinner,
  Surface,
  Switch,
  Tabs,
  TextField,
  Tooltip,
} from "@heroui/react";
import { Pencil, Plus, Trash2 } from "lucide-react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { FormSelect } from "../components/FormSelect";
import {
  ACCOUNT_TYPE_LABELS,
  CATEGORY_TYPE_LABELS,
} from "../config/constants";
import { useApp } from "../context/AppContext";
import { ngkosService } from "../services/ngkosService";
import type {
  AccountBalance,
  AccountType,
  Category,
  CategoryType,
} from "../types/schema";
import { formatRupiah, parseAmount, tryParseAmount } from "../utils/currency";

const ACCOUNT_TYPE_OPTIONS = [
  { id: "cash", label: ACCOUNT_TYPE_LABELS.cash },
  { id: "bank", label: ACCOUNT_TYPE_LABELS.bank },
  { id: "ewallet", label: ACCOUNT_TYPE_LABELS.ewallet },
] as const;

const CATEGORY_TYPE_OPTIONS = [
  { id: "expense", label: CATEGORY_TYPE_LABELS.expense },
  { id: "income", label: CATEGORY_TYPE_LABELS.income },
] as const;

export function MasterDataPage() {
  const { dataVersion, notifyDataChanged, showToast } = useApp();

  const [activeTab, setActiveTab] = useState<"accounts" | "categories">(
    "accounts"
  );
  const [accounts, setAccounts] = useState<AccountBalance[]>([]);
  const [categories, setCategories] = useState<Category[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  // Account Modal
  const [accModalOpen, setAccModalOpen] = useState(false);
  const [editingAcc, setEditingAcc] = useState<AccountBalance | null>(null);
  const [accName, setAccName] = useState("");
  const [accType, setAccType] = useState<AccountType>("bank");
  const [accInitialInput, setAccInitialInput] = useState("0");
  const [accError, setAccError] = useState<string | null>(null);
  const [deletingAcc, setDeletingAcc] = useState<AccountBalance | null>(null);

  // Category Modal
  const [catModalOpen, setCatModalOpen] = useState(false);
  const [editingCat, setEditingCat] = useState<Category | null>(null);
  const [catName, setCatName] = useState("");
  const [catType, setCatType] = useState<CategoryType>("expense");
  const [catError, setCatError] = useState<string | null>(null);
  const [deletingCat, setDeletingCat] = useState<Category | null>(null);

  const [isBusy, setIsBusy] = useState(false);

  useEffect(() => {
    let active = true;
    setIsLoading(true);

    async function load() {
      const [accBalances, cats] = await Promise.all([
        ngkosService.getAccountBalances({ includeInactive: true }),
        ngkosService.listCategories({ activeOnly: false }),
      ]);
      if (!active) return;
      setAccounts(accBalances);
      setCategories(cats);
      setIsLoading(false);
    }

    void load();
    return () => {
      active = false;
    };
  }, [dataVersion]);

  const openCreateAcc = () => {
    setEditingAcc(null);
    setAccName("");
    setAccType("bank");
    setAccInitialInput("0");
    setAccError(null);
    setAccModalOpen(true);
  };

  const openEditAcc = (acc: AccountBalance) => {
    setEditingAcc(acc);
    setAccName(acc.name);
    setAccType(acc.type);
    setAccInitialInput(String(acc.initial_balance));
    setAccError(null);
    setAccModalOpen(true);
  };

  const handleSaveAcc = async (e: FormEvent) => {
    e.preventDefault();
    setAccError(null);
    try {
      const name = accName.trim();
      if (!name) throw new Error("Nama akun wajib diisi.");
      const initialBalance = parseAmount(accInitialInput.trim() || "0", {
        allowZero: true,
        allowNegative: true,
        fieldLabel: "Saldo awal",
      });

      setIsBusy(true);
      if (editingAcc) {
        await ngkosService.updateAccount(editingAcc.id, {
          name,
          type: accType,
          initial_balance: initialBalance,
        });
      } else {
        await ngkosService.createAccount({
          name,
          type: accType,
          initial_balance: initialBalance,
        });
      }
      setAccModalOpen(false);
      notifyDataChanged();
      showToast(editingAcc ? "Akun diperbarui." : "Akun baru ditambahkan.");
    } catch (err) {
      setAccError(err instanceof Error ? err.message : "Gagal menyimpan akun.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleToggleAcc = async (acc: AccountBalance, next: boolean) => {
    try {
      await ngkosService.updateAccount(acc.id, { is_active: next });
      notifyDataChanged();
      showToast(
        next
          ? `Akun "${acc.name}" diaktifkan.`
          : `Akun "${acc.name}" dinonaktifkan.`
      );
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal mengubah status akun.",
        "danger"
      );
    }
  };

  const handleDeleteAcc = async () => {
    if (!deletingAcc) return;
    try {
      setIsBusy(true);
      await ngkosService.deleteAccount(deletingAcc.id);
      setDeletingAcc(null);
      notifyDataChanged();
      showToast("Akun dihapus.");
    } catch (err) {
      setDeletingAcc(null);
      showToast(
        err instanceof Error ? err.message : "Gagal menghapus akun.",
        "danger"
      );
    } finally {
      setIsBusy(false);
    }
  };

  const openCreateCat = (defaultType: CategoryType = "expense") => {
    setEditingCat(null);
    setCatName("");
    setCatType(defaultType);
    setCatError(null);
    setCatModalOpen(true);
  };

  const openEditCat = (cat: Category) => {
    setEditingCat(cat);
    setCatName(cat.name);
    setCatType(cat.type);
    setCatError(null);
    setCatModalOpen(true);
  };

  const handleSaveCat = async (e: FormEvent) => {
    e.preventDefault();
    setCatError(null);
    try {
      const name = catName.trim();
      if (!name) throw new Error("Nama kategori wajib diisi.");

      setIsBusy(true);
      if (editingCat) {
        await ngkosService.updateCategory(editingCat.id, {
          name,
          type: catType,
        });
      } else {
        await ngkosService.createCategory({
          name,
          type: catType,
        });
      }
      setCatModalOpen(false);
      notifyDataChanged();
      showToast(
        editingCat ? "Kategori diperbarui." : "Kategori baru ditambahkan."
      );
    } catch (err) {
      setCatError(
        err instanceof Error ? err.message : "Gagal menyimpan kategori."
      );
    } finally {
      setIsBusy(false);
    }
  };

  const handleToggleCat = async (cat: Category, next: boolean) => {
    try {
      await ngkosService.updateCategory(cat.id, { is_active: next });
      notifyDataChanged();
      showToast(
        next
          ? `Kategori "${cat.name}" diaktifkan.`
          : `Kategori "${cat.name}" dinonaktifkan.`
      );
    } catch (err) {
      showToast(
        err instanceof Error ? err.message : "Gagal mengubah status kategori.",
        "danger"
      );
    }
  };

  const handleDeleteCat = async () => {
    if (!deletingCat) return;
    try {
      setIsBusy(true);
      await ngkosService.deleteCategory(deletingCat.id);
      setDeletingCat(null);
      notifyDataChanged();
      showToast("Kategori dihapus.");
    } catch (err) {
      setDeletingCat(null);
      showToast(
        err instanceof Error ? err.message : "Gagal menghapus kategori.",
        "danger"
      );
    } finally {
      setIsBusy(false);
    }
  };

  const expenseCats = categories.filter((c) => c.type === "expense");
  const incomeCats = categories.filter((c) => c.type === "income");
  const initialPreview = accInitialInput.trim()
    ? tryParseAmount(accInitialInput, { allowZero: true, allowNegative: true })
    : null;

  return (
    <div className="flex flex-col gap-5">
      <Tabs
        selectedKey={activeTab}
        onSelectionChange={(key) =>
          setActiveTab(String(key) as "accounts" | "categories")
        }
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Tabs.ListContainer>
            <Tabs.List aria-label="Master data">
              <Tabs.Tab id="accounts">
                Akun ({accounts.length})
                <Tabs.Indicator />
              </Tabs.Tab>
              <Tabs.Tab id="categories">
                Kategori ({categories.length})
                <Tabs.Indicator />
              </Tabs.Tab>
            </Tabs.List>
          </Tabs.ListContainer>

          {activeTab === "accounts" ? (
            <Button variant="primary" size="sm" onPress={openCreateAcc}>
              <Plus className="size-4" />
              <span>Tambah Akun</span>
            </Button>
          ) : (
            <Button
              variant="primary"
              size="sm"
              onPress={() => openCreateCat("expense")}
            >
              <Plus className="size-4" />
              <span>Tambah Kategori</span>
            </Button>
          )}
        </div>

        <Tabs.Panel id="accounts" className="pt-4">
          {isLoading ? (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              <Skeleton className="h-40 rounded-3xl" />
              <Skeleton className="h-40 rounded-3xl" />
              <Skeleton className="h-40 rounded-3xl" />
            </div>
          ) : (
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {accounts.map((acc) => (
                <Card
                  key={acc.id}
                  className={!acc.is_active ? "opacity-65" : undefined}
                >
                  <Card.Header className="flex-row items-start justify-between gap-2 pb-2">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <Card.Title>{acc.name}</Card.Title>
                        <Chip size="sm" variant="soft" color="default">
                          <Chip.Label>
                            {ACCOUNT_TYPE_LABELS[acc.type]}
                          </Chip.Label>
                        </Chip>
                      </div>
                      {!acc.is_active && (
                        <Chip
                          size="sm"
                          variant="soft"
                          color="warning"
                          className="mt-1"
                        >
                          <Chip.Label>Nonaktif</Chip.Label>
                        </Chip>
                      )}
                    </div>

                    <Switch
                      size="sm"
                      isSelected={acc.is_active}
                      onChange={(val) => handleToggleAcc(acc, val)}
                      aria-label={`Aktifkan akun ${acc.name}`}
                    >
                      <Switch.Control>
                        <Switch.Thumb />
                      </Switch.Control>
                    </Switch>
                  </Card.Header>

                  <Card.Content className="gap-3 pt-0">
                    <Surface
                      variant="secondary"
                      className="grid grid-cols-2 gap-2 rounded-xl p-3"
                    >
                      <div>
                        <div className="text-xs text-muted">Saldo Awal</div>
                        <div className="font-mono-num text-xs font-medium text-foreground">
                          {formatRupiah(acc.initial_balance)}
                        </div>
                      </div>
                      <div>
                        <div className="text-xs text-muted">Saldo Berjalan</div>
                        <div
                          className={`font-mono-num text-sm font-semibold ${
                            acc.current_balance < 0
                              ? "text-danger"
                              : "text-accent-soft-foreground"
                          }`}
                        >
                          {formatRupiah(acc.current_balance)}
                        </div>
                      </div>
                    </Surface>
                  </Card.Content>

                  <Card.Footer className="justify-end gap-1 pt-0">
                    <Tooltip delay={300}>
                      <Tooltip.Trigger>
                        <Button
                          isIconOnly
                          size="sm"
                          variant="ghost"
                          aria-label="Edit akun"
                          onPress={() => openEditAcc(acc)}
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
                          aria-label="Hapus akun"
                          onPress={() => setDeletingAcc(acc)}
                        >
                          <Trash2 className="size-3.5 text-danger" />
                        </Button>
                      </Tooltip.Trigger>
                      <Tooltip.Content>Hapus</Tooltip.Content>
                    </Tooltip>
                  </Card.Footer>
                </Card>
              ))}
            </div>
          )}
        </Tabs.Panel>

        <Tabs.Panel id="categories" className="pt-4">
          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            {/* Expense Categories */}
            <Card>
              <Card.Header className="flex-row items-center justify-between gap-2">
                <Card.Title>
                  Kategori Pengeluaran ({expenseCats.length})
                </Card.Title>
                <Button
                  size="sm"
                  variant="secondary"
                  onPress={() => openCreateCat("expense")}
                >
                  <Plus className="size-3.5" />
                  <span>Tambah</span>
                </Button>
              </Card.Header>
              <Card.Content className="gap-0">
                {expenseCats.map((cat, idx) => (
                  <div key={cat.id}>
                    {idx > 0 && <Separator />}
                    <div
                      className={`flex items-center justify-between gap-2 py-2.5 ${
                        !cat.is_active ? "opacity-60" : ""
                      }`}
                    >
                      <span className="text-sm text-foreground">
                        {cat.name}
                      </span>
                      <div className="flex items-center gap-1.5">
                        <Switch
                          size="sm"
                          isSelected={cat.is_active}
                          onChange={(val) => handleToggleCat(cat, val)}
                          aria-label={`Aktifkan kategori ${cat.name}`}
                        >
                          <Switch.Control>
                            <Switch.Thumb />
                          </Switch.Control>
                        </Switch>
                        <Button
                          isIconOnly
                          size="sm"
                          variant="ghost"
                          aria-label="Edit kategori"
                          onPress={() => openEditCat(cat)}
                        >
                          <Pencil className="size-3.5" />
                        </Button>
                        <Button
                          isIconOnly
                          size="sm"
                          variant="ghost"
                          aria-label="Hapus kategori"
                          onPress={() => setDeletingCat(cat)}
                        >
                          <Trash2 className="size-3.5 text-danger" />
                        </Button>
                      </div>
                    </div>
                  </div>
                ))}
              </Card.Content>
            </Card>

            {/* Income Categories */}
            <Card>
              <Card.Header className="flex-row items-center justify-between gap-2">
                <Card.Title>
                  Kategori Pemasukan ({incomeCats.length})
                </Card.Title>
                <Button
                  size="sm"
                  variant="secondary"
                  onPress={() => openCreateCat("income")}
                >
                  <Plus className="size-3.5" />
                  <span>Tambah</span>
                </Button>
              </Card.Header>
              <Card.Content className="gap-0">
                {incomeCats.map((cat, idx) => (
                  <div key={cat.id}>
                    {idx > 0 && <Separator />}
                    <div
                      className={`flex items-center justify-between gap-2 py-2.5 ${
                        !cat.is_active ? "opacity-60" : ""
                      }`}
                    >
                      <span className="text-sm text-foreground">
                        {cat.name}
                      </span>
                      <div className="flex items-center gap-1.5">
                        <Switch
                          size="sm"
                          isSelected={cat.is_active}
                          onChange={(val) => handleToggleCat(cat, val)}
                          aria-label={`Aktifkan kategori ${cat.name}`}
                        >
                          <Switch.Control>
                            <Switch.Thumb />
                          </Switch.Control>
                        </Switch>
                        <Button
                          isIconOnly
                          size="sm"
                          variant="ghost"
                          aria-label="Edit kategori"
                          onPress={() => openEditCat(cat)}
                        >
                          <Pencil className="size-3.5" />
                        </Button>
                        <Button
                          isIconOnly
                          size="sm"
                          variant="ghost"
                          aria-label="Hapus kategori"
                          onPress={() => setDeletingCat(cat)}
                        >
                          <Trash2 className="size-3.5 text-danger" />
                        </Button>
                      </div>
                    </div>
                  </div>
                ))}
              </Card.Content>
            </Card>
          </div>
        </Tabs.Panel>
      </Tabs>

      {/* Account Form Modal */}
      <Modal.Backdrop
        isOpen={accModalOpen}
        onOpenChange={setAccModalOpen}
        variant="blur"
        isDismissable={!isBusy}
      >
        <Modal.Container size="sm" placement="center">
          <Modal.Dialog>
            <Modal.CloseTrigger />
            <Modal.Header>
              <Modal.Heading>
                {editingAcc ? "Edit Akun" : "Tambah Akun Baru"}
              </Modal.Heading>
            </Modal.Header>

            <form onSubmit={handleSaveAcc}>
              <Modal.Body className="flex flex-col gap-4">
                {accError && (
                  <Alert status="danger">
                    <Alert.Indicator />
                    <Alert.Content>
                      <Alert.Description>{accError}</Alert.Description>
                    </Alert.Content>
                  </Alert>
                )}

                <TextField
                  fullWidth
                  isRequired
                  name="accName"
                  value={accName}
                  onChange={setAccName}
                >
                  <Label>Nama Akun</Label>
                  <Input autoFocus placeholder="cth: BCA, GoPay, Dompet" />
                </TextField>

                <FormSelect
                  label="Tipe Akun"
                  value={accType}
                  onChange={(val) => setAccType(val as AccountType)}
                  options={ACCOUNT_TYPE_OPTIONS}
                />

                <TextField
                  fullWidth
                  name="accInitial"
                  value={accInitialInput}
                  onChange={setAccInitialInput}
                >
                  <Label>Saldo Awal (Rp)</Label>
                  <Input className="font-mono-num" placeholder="0" />
                  {initialPreview !== null && (
                    <Description className="font-mono-num">
                      = {formatRupiah(initialPreview)}
                    </Description>
                  )}
                </TextField>
              </Modal.Body>

              <Modal.Footer className="mt-4">
                <Button
                  type="button"
                  variant="tertiary"
                  size="sm"
                  isDisabled={isBusy}
                  onPress={() => setAccModalOpen(false)}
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
                    "Simpan Akun"
                  )}
                </Button>
              </Modal.Footer>
            </form>
          </Modal.Dialog>
        </Modal.Container>
      </Modal.Backdrop>

      {/* Category Form Modal */}
      <Modal.Backdrop
        isOpen={catModalOpen}
        onOpenChange={setCatModalOpen}
        variant="blur"
        isDismissable={!isBusy}
      >
        <Modal.Container size="sm" placement="center">
          <Modal.Dialog>
            <Modal.CloseTrigger />
            <Modal.Header>
              <Modal.Heading>
                {editingCat ? "Edit Kategori" : "Tambah Kategori Baru"}
              </Modal.Heading>
            </Modal.Header>

            <form onSubmit={handleSaveCat}>
              <Modal.Body className="flex flex-col gap-4">
                {catError && (
                  <Alert status="danger">
                    <Alert.Indicator />
                    <Alert.Content>
                      <Alert.Description>{catError}</Alert.Description>
                    </Alert.Content>
                  </Alert>
                )}

                <TextField
                  fullWidth
                  isRequired
                  name="catName"
                  value={catName}
                  onChange={setCatName}
                >
                  <Label>Nama Kategori</Label>
                  <Input autoFocus placeholder="cth: Kesehatan, Bonus" />
                </TextField>

                <FormSelect
                  label="Tipe Kategori"
                  value={catType}
                  onChange={(val) => setCatType(val as CategoryType)}
                  options={CATEGORY_TYPE_OPTIONS}
                />
              </Modal.Body>

              <Modal.Footer className="mt-4">
                <Button
                  type="button"
                  variant="tertiary"
                  size="sm"
                  isDisabled={isBusy}
                  onPress={() => setCatModalOpen(false)}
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
                    "Simpan Kategori"
                  )}
                </Button>
              </Modal.Footer>
            </form>
          </Modal.Dialog>
        </Modal.Container>
      </Modal.Backdrop>

      <ConfirmDialog
        isOpen={Boolean(deletingAcc)}
        onOpenChange={(open) => {
          if (!open) setDeletingAcc(null);
        }}
        title="Hapus Akun?"
        description={
          deletingAcc
            ? `Akun "${deletingAcc.name}" akan dihapus permanen jika belum pernah dipakai pada transaksi.`
            : ""
        }
        confirmLabel="Hapus"
        isLoading={isBusy}
        onConfirm={handleDeleteAcc}
      />

      <ConfirmDialog
        isOpen={Boolean(deletingCat)}
        onOpenChange={(open) => {
          if (!open) setDeletingCat(null);
        }}
        title="Hapus Kategori?"
        description={
          deletingCat
            ? `Kategori "${deletingCat.name}" akan dihapus permanen jika tidak digunakan oleh transaksi atau tagihan rutin.`
            : ""
        }
        confirmLabel="Hapus"
        isLoading={isBusy}
        onConfirm={handleDeleteCat}
      />
    </div>
  );
}
