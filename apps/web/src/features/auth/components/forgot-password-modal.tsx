import { useState, type FormEvent } from "react";
import { Link } from "react-router";
import {
  Alert,
  Button,
  FieldError,
  Input,
  Label,
  Modal,
  TextField,
} from "@heroui/react";
import { forgotPasswordSchema } from "@/features/auth/schemas";

export interface ForgotPasswordModalProps {
  isOpen: boolean;
  onOpenChange: (open: boolean) => void;
  defaultEmail?: string;
}

export function ForgotPasswordModal({
  isOpen,
  onOpenChange,
  defaultEmail = "",
}: ForgotPasswordModalProps) {
  const [email, setEmail] = useState(defaultEmail);
  const [emailError, setEmailError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  const handleOpenChange = (open: boolean) => {
    if (open) {
      setEmail(defaultEmail);
      setEmailError(null);
      setFeedback(null);
    }
    onOpenChange(open);
  };

  const handleSubmit = (e: FormEvent) => {
    e.preventDefault();
    const parsed = forgotPasswordSchema.shape.email.safeParse(email);
    if (!parsed.success) {
      setEmailError(parsed.error.issues[0]?.message ?? "Email belum valid.");
      return;
    }

    setEmailError(null);
    setFeedback(
      `Simulasi flow: tautan pemulihan untuk ${parsed.data} siap diuji.`
    );
  };

  return (
    <Modal.Backdrop
      isOpen={isOpen}
      onOpenChange={handleOpenChange}
      variant="blur"
    >
      <Modal.Container size="sm" placement="center">
        <Modal.Dialog>
          <Modal.CloseTrigger />
          <Modal.Header>
            <Modal.Heading>Pemulihan Kata Sandi</Modal.Heading>
          </Modal.Header>
          <form onSubmit={handleSubmit} noValidate>
            <Modal.Body className="flex flex-col gap-3">
              <p className="text-xs text-muted">
                Masukkan email akun pribadimu untuk mengirim tautan reset kata
                sandi.
              </p>

              <TextField
                isRequired
                isInvalid={Boolean(emailError)}
                value={email}
                onChange={(val) => {
                  setEmail(val);
                  if (emailError) setEmailError(null);
                }}
                type="email"
                autoComplete="email"
                name="forgotEmail"
              >
                <Label>Email</Label>
                <Input placeholder="nama@email.com" />
                <FieldError>{emailError}</FieldError>
              </TextField>

              {feedback && (
                <Alert status="success">
                  <Alert.Content>
                    <Alert.Description className="flex flex-col gap-1.5 text-xs">
                      <span>{feedback}</span>
                      <Link
                        to="/reset-password?token=demo-reset-token"
                        onClick={() => handleOpenChange(false)}
                        className="font-semibold underline"
                      >
                        Lanjut ke halaman atur ulang kata sandi
                      </Link>
                    </Alert.Description>
                  </Alert.Content>
                </Alert>
              )}
            </Modal.Body>
            <Modal.Footer className="pt-2">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onPress={() => handleOpenChange(false)}
              >
                Batal
              </Button>
              <Button type="submit" variant="primary" size="sm">
                Kirim Tautan
              </Button>
            </Modal.Footer>
          </form>
        </Modal.Dialog>
      </Modal.Container>
    </Modal.Backdrop>
  );
}
