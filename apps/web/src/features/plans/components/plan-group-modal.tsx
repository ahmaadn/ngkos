import { useState, type FormEvent } from "react";
import {
  Alert,
  Button,
  Input,
  Label,
  Modal,
  Separator,
  Spinner,
  TextField,
} from "@heroui/react";
import {
  useCreatePlanGroup,
  useUpdatePlanGroup,
} from "@/features/plans/api/use-plans";
import type { PlanGroupSummary } from "@/lib/types";

interface PlanGroupModalProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  group?: PlanGroupSummary | null;
  onSaved: () => void;
}

export function PlanGroupModal({
  isOpen,
  onOpenChange,
  group = null,
  onSaved,
}: PlanGroupModalProps) {
  return (
    <Modal.Backdrop
      isOpen={isOpen}
      onOpenChange={onOpenChange}
      variant="blur"
    >
      <Modal.Container size="sm" placement="center">
        {isOpen ? (
          <PlanGroupModalDialog
            key={group ? group.group_id : "new"}
            group={group}
            onOpenChange={onOpenChange}
            onSaved={onSaved}
          />
        ) : null}
      </Modal.Container>
    </Modal.Backdrop>
  );
}

function PlanGroupModalDialog({
  group = null,
  onOpenChange,
  onSaved,
}: {
  group?: PlanGroupSummary | null;
  onOpenChange: (open: boolean) => void;
  onSaved: () => void;
}) {
  const isEditing = Boolean(group);

  const createPlanGroup = useCreatePlanGroup();
  const updatePlanGroup = useUpdatePlanGroup();

  const [name, setName] = useState(() => group?.group_name ?? "");
  const [description, setDescription] = useState(() => group?.description ?? "");
  const [targetMonth, setTargetMonth] = useState(
    () => group?.target_month ?? ""
  );
  const [sortOrder, setSortOrder] = useState(() =>
    group ? String(group.sort_order) : "1"
  );
  const [error, setError] = useState<string | null>(null);
  const isSubmitting = createPlanGroup.isPending || updatePlanGroup.isPending;

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);

    try {
      const trimmedName = name.trim();
      if (!trimmedName) {
        throw new Error("Nama grup rencana wajib diisi.");
      }
      const orderNum = Number.parseInt(sortOrder, 10);
      const safeOrder = Number.isInteger(orderNum) ? orderNum : 0;

      if (group) {
        await updatePlanGroup.mutateAsync({
          id: group.group_id,
          input: {
            name: trimmedName,
            description: description.trim(),
            target_month: targetMonth.trim() || null,
            sort_order: safeOrder,
          },
        });
      } else {
        await createPlanGroup.mutateAsync({
          name: trimmedName,
          description: description.trim(),
          target_month: targetMonth.trim() || null,
          sort_order: safeOrder,
        });
      }

      onOpenChange(false);
      onSaved();
    } catch (err) {
      setError(
        err instanceof Error ? err.message : "Gagal menyimpan grup rencana."
      );
    }
  };

  return (
        <Modal.Dialog>
          <Modal.CloseTrigger />
          <Modal.Header>
            <Modal.Heading>
              {isEditing ? "Edit Grup Rencana" : "Buat Grup Rencana Baru"}
            </Modal.Heading>
          </Modal.Header>

          <form onSubmit={handleSubmit}>
            <Modal.Body className="flex flex-col gap-4">
              {error && (
                <Alert status="danger">
                  <Alert.Indicator />
                  <Alert.Content>
                    <Alert.Description>{error}</Alert.Description>
                  </Alert.Content>
                </Alert>
              )}

              <TextField
                fullWidth
                isRequired
                name="groupName"
                value={name}
                onChange={setName}
              >
                <Label>Nama Grup</Label>
                <Input
                  autoFocus
                  variant="secondary"
                  placeholder="cth: Setup Meja Belajar, Upgrade Kos"
                />
              </TextField>

              <TextField
                fullWidth
                name="description"
                value={description}
                onChange={setDescription}
              >
                <Label>Deskripsi (Opsional)</Label>
                <Input
                  variant="secondary"
                  placeholder="Catatan singkat tentang grup ini"
                />
              </TextField>

              <div className="grid grid-cols-2 gap-3">
                <TextField
                  fullWidth
                  name="targetMonth"
                  type="month"
                  value={targetMonth}
                  onChange={setTargetMonth}
                >
                  <Label>Target Bulan</Label>
                  <Input variant="secondary" />
                </TextField>

                <TextField
                  fullWidth
                  name="sortOrder"
                  type="number"
                  value={sortOrder}
                  onChange={setSortOrder}
                >
                  <Label>Urutan</Label>
                  <Input variant="secondary" className="font-mono-num" />
                </TextField>
              </div>
            </Modal.Body>

            <Separator className="mt-4" />

            <Modal.Footer className="pt-3">
              <Button
                type="button"
                variant="tertiary"
                size="sm"
                isDisabled={isSubmitting}
                onPress={() => onOpenChange(false)}
              >
                Batal
              </Button>
              <Button
                type="submit"
                variant="primary"
                size="sm"
                isDisabled={isSubmitting}
              >
                {isSubmitting ? (
                  <>
                    <Spinner color="current" size="sm" />
                    <span>Menyimpan...</span>
                  </>
                ) : isEditing ? (
                  "Simpan Perubahan"
                ) : (
                  "Buat Grup"
                )}
              </Button>
            </Modal.Footer>
          </form>
        </Modal.Dialog>
  );
}
