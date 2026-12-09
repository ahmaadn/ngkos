import { useEffect, useState, type FormEvent } from "react";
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
import { ngkosService } from "../services/ngkosService";
import type { PlanGroupSummary } from "../types/schema";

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
  const isEditing = Boolean(group);

  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [targetMonth, setTargetMonth] = useState("");
  const [sortOrder, setSortOrder] = useState("0");
  const [error, setError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  useEffect(() => {
    if (!isOpen) return;
    setError(null);
    if (group) {
      setName(group.group_name);
      setDescription(group.description);
      setTargetMonth(group.target_month ?? "");
      setSortOrder(String(group.sort_order));
    } else {
      setName("");
      setDescription("");
      setTargetMonth("");
      setSortOrder("1");
    }
  }, [isOpen, group]);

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

      setIsSubmitting(true);
      if (group) {
        await ngkosService.updatePlanGroup(group.group_id, {
          name: trimmedName,
          description: description.trim(),
          target_month: targetMonth.trim() || null,
          sort_order: safeOrder,
        });
      } else {
        await ngkosService.createPlanGroup({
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
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <Modal.Backdrop
      isOpen={isOpen}
      onOpenChange={onOpenChange}
      variant="blur"
      isDismissable={!isSubmitting}
    >
      <Modal.Container size="sm" placement="center">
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
      </Modal.Container>
    </Modal.Backdrop>
  );
}
