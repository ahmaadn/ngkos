import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router";
import {
  Alert,
  Button,
  FieldError,
  Input,
  InputGroup,
  Label,
  Spinner,
  TextField,
} from "@heroui/react";
import { ArrowLeft, Check, Eye, EyeOff, KeyRound } from "lucide-react";
import { useConfirmPasswordReset } from "@/features/auth/api/use-password-reset";
import { resetPasswordSchema } from "@/features/auth/schemas";

export interface ResetPasswordFormProps {
  onSuccess?: () => void;
}

export function ResetPasswordForm({ onSuccess }: ResetPasswordFormProps) {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const confirmReset = useConfirmPasswordReset();
  const initialToken = searchParams.get("token") ?? "";

  const [token, setToken] = useState(initialToken);
  const [newPassword, setNewPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showNewPassword, setShowNewPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const [tokenError, setTokenError] = useState<string | null>(null);
  const [newPasswordError, setNewPasswordError] = useState<string | null>(null);
  const [confirmPasswordError, setConfirmPasswordError] = useState<
    string | null
  >(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [isSuccess, setIsSuccess] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setTokenError(null);
    setNewPasswordError(null);
    setConfirmPasswordError(null);

    const parsed = resetPasswordSchema.safeParse({
      token,
      newPassword,
      confirmPassword,
    });

    if (!parsed.success) {
      for (const issue of parsed.error.issues) {
        const field = issue.path[0];
        if (field === "token") setTokenError(issue.message);
        if (field === "newPassword") setNewPasswordError(issue.message);
        if (field === "confirmPassword") setConfirmPasswordError(issue.message);
      }
      return;
    }

    try {
      await confirmReset.mutateAsync({
        token: parsed.data.token,
        newPassword: parsed.data.newPassword,
      });
      setIsSuccess(true);
      onSuccess?.();
    } catch (err) {
      setFormError(
        err instanceof Error
          ? err.message
          : "Token tidak valid atau sudah kedaluwarsa."
      );
    }
  };

  if (isSuccess) {
    return (
      <div className="py-6 text-center">
        <div className="mx-auto mb-3.5 flex size-12 items-center justify-center rounded-3xl bg-accent text-accent-foreground shadow-sm">
          <Check className="size-6 stroke-[2.5]" />
        </div>
        <h2 className="text-lg font-bold text-foreground">
          Kata Sandi Diperbarui
        </h2>
        <p className="mt-1.5 text-sm text-muted">
          Kata sandi akunmu berhasil diatur ulang. Silakan masuk kembali
          menggunakan kata sandi baru.
        </p>
        <div className="mt-6">
          <Button
            type="button"
            variant="primary"
            fullWidth
            onPress={() => navigate("/login")}
            className="font-semibold"
          >
            <ArrowLeft className="size-4" />
            <span>Kembali ke Halaman Masuk</span>
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-5">
      <div>
        <Button
          type="button"
          variant="ghost"
          size="sm"
          onPress={() => navigate("/login")}
          className="-ml-2 text-muted hover:text-foreground"
        >
          <ArrowLeft className="size-3.5" />
          <span>Kembali ke Masuk</span>
        </Button>
        <h1 className="mt-3 font-heading text-2xl font-bold tracking-tight text-foreground">
          Atur Ulang Kata Sandi
        </h1>
        <p className="mt-1 text-sm text-muted">
          Masukkan token pemulihan dan kata sandi baru untuk akun Ngkos kamu.
        </p>
      </div>

      {formError && (
        <Alert status="danger">
          <Alert.Content>
            <Alert.Description className="text-xs">
              {formError}
            </Alert.Description>
          </Alert.Content>
        </Alert>
      )}

      <form onSubmit={handleSubmit} noValidate className="flex flex-col gap-4">
        <TextField
          isRequired
          isInvalid={Boolean(tokenError)}
          value={token}
          onChange={(val) => {
            setToken(val);
            if (tokenError) setTokenError(null);
          }}
          name="resetToken"
        >
          <Label className="text-xs font-semibold">Token Pemulihan</Label>
          <Input placeholder="Tempel token dari email" variant="secondary" />
          <FieldError>{tokenError}</FieldError>
        </TextField>

        <TextField
          isRequired
          isInvalid={Boolean(newPasswordError)}
          value={newPassword}
          onChange={(val) => {
            setNewPassword(val);
            if (newPasswordError) setNewPasswordError(null);
          }}
          name="newPassword"
          autoComplete="new-password"
        >
          <Label className="text-xs font-semibold">Kata Sandi Baru</Label>
          <InputGroup variant="secondary">
            <InputGroup.Input
              type={showNewPassword ? "text" : "password"}
              placeholder="Minimal 8 karakter"
            />
            <InputGroup.Suffix className="pr-1">
              <Button
                isIconOnly
                type="button"
                variant="ghost"
                size="sm"
                aria-label={
                  showNewPassword
                    ? "Sembunyikan kata sandi baru"
                    : "Lihat kata sandi baru"
                }
                onPress={() => setShowNewPassword((prev) => !prev)}
              >
                {showNewPassword ? (
                  <EyeOff className="size-4 text-muted" />
                ) : (
                  <Eye className="size-4 text-muted" />
                )}
              </Button>
            </InputGroup.Suffix>
          </InputGroup>
          <FieldError>{newPasswordError}</FieldError>
        </TextField>

        <TextField
          isRequired
          isInvalid={Boolean(confirmPasswordError)}
          value={confirmPassword}
          onChange={(val) => {
            setConfirmPassword(val);
            if (confirmPasswordError) setConfirmPasswordError(null);
          }}
          name="confirmPassword"
          autoComplete="new-password"
        >
          <Label className="text-xs font-semibold">
            Konfirmasi Kata Sandi Baru
          </Label>
          <InputGroup variant="secondary">
            <InputGroup.Input
              type={showConfirmPassword ? "text" : "password"}
              placeholder="Ulangi kata sandi baru"
            />
            <InputGroup.Suffix className="pr-1">
              <Button
                isIconOnly
                type="button"
                variant="ghost"
                size="sm"
                aria-label={
                  showConfirmPassword
                    ? "Sembunyikan konfirmasi kata sandi"
                    : "Lihat konfirmasi kata sandi"
                }
                onPress={() => setShowConfirmPassword((prev) => !prev)}
              >
                {showConfirmPassword ? (
                  <EyeOff className="size-4 text-muted" />
                ) : (
                  <Eye className="size-4 text-muted" />
                )}
              </Button>
            </InputGroup.Suffix>
          </InputGroup>
          <FieldError>{confirmPasswordError}</FieldError>
        </TextField>

        <Button
          type="submit"
          variant="primary"
          fullWidth
          isDisabled={confirmReset.isPending}
          className="mt-1 font-semibold"
        >
          {confirmReset.isPending ? (
            <>
              <Spinner size="sm" color="current" />
              <span>Memproses...</span>
            </>
          ) : (
            <>
              <KeyRound className="size-4" />
              <span>Simpan Kata Sandi Baru</span>
            </>
          )}
        </Button>
      </form>
    </div>
  );
}
