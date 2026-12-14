import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router";
import {
  Alert,
  Button,
  FieldError,
  Input,
  Label,
  Spinner,
  TextField,
} from "@heroui/react";
import { ArrowLeft, MailCheck, Send } from "lucide-react";
import { useRequestPasswordReset } from "@/features/auth/api/use-password-reset";
import { forgotPasswordSchema } from "@/features/auth/schemas";

interface ForgotLocationState {
  defaultEmail?: string;
}

export function ForgotPasswordForm() {
  const location = useLocation();
  const navigate = useNavigate();
  const state = (location.state as ForgotLocationState | null) ?? null;
  const requestReset = useRequestPasswordReset();

  const [email, setEmail] = useState(state?.defaultEmail ?? "");
  const [emailError, setEmailError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [submittedEmail, setSubmittedEmail] = useState<string | null>(null);
  const [serverMessage, setServerMessage] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    const parsed = forgotPasswordSchema.safeParse({ email });
    if (!parsed.success) {
      setEmailError(parsed.error.issues[0]?.message ?? "Email belum valid.");
      return;
    }

    setEmailError(null);
    try {
      const res = await requestReset.mutateAsync(parsed.data.email);
      setServerMessage(res.message);
      setSubmittedEmail(parsed.data.email);
    } catch (err) {
      setFormError(
        err instanceof Error
          ? err.message
          : "Gagal mengirim instruksi pemulihan kata sandi."
      );
    }
  };

  if (submittedEmail) {
    return (
      <div className="py-4 text-center">
        <div className="mx-auto mb-3.5 flex size-12 items-center justify-center rounded-3xl bg-accent text-accent-foreground shadow-sm">
          <MailCheck className="size-6 stroke-[2.2]" />
        </div>
        <h1 className="font-heading text-xl font-bold text-foreground">
          Tautan Pemulihan Terkirim
        </h1>
        <p className="mt-1.5 text-sm text-muted">
          {serverMessage ??
            `Jika ${submittedEmail} terdaftar, instruksi reset kata sandi telah dikirim ke kotak masukmu.`}
        </p>

        <Alert status="accent" className="mt-5 text-left">
          <Alert.Content>
            <Alert.Description className="flex flex-col gap-1.5 text-xs">
              <span>
                Periksa email dari Ngkos dan klik tautan reset atau salin token
                pemulihannya.
              </span>
              <Link
                to="/reset-password"
                className="font-semibold text-link underline"
              >
                Sudah menerima token? Atur ulang kata sandi
              </Link>
            </Alert.Description>
          </Alert.Content>
        </Alert>

        <div className="mt-6 flex flex-col gap-2">
          <Button
            type="button"
            variant="tertiary"
            size="md"
            fullWidth
            onPress={() => setSubmittedEmail(null)}
          >
            Kirim Ulang ke Email Lain
          </Button>
          <Button
            type="button"
            variant="ghost"
            size="md"
            fullWidth
            onPress={() => navigate("/login")}
          >
            <ArrowLeft className="size-4" />
            <span>Kembali ke Masuk</span>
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
          Pemulihan Kata Sandi
        </h1>
        <p className="mt-1 text-sm text-muted">
          Masukkan email akun pribadimu untuk menerima tautan reset kata sandi.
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
          <Label className="text-xs font-semibold">Email</Label>
          <Input placeholder="nama@email.com" variant="secondary" />
          <FieldError>{emailError}</FieldError>
        </TextField>

        <Button
          type="submit"
          variant="primary"
          fullWidth
          isDisabled={requestReset.isPending}
          className="mt-1 font-semibold"
        >
          {requestReset.isPending ? (
            <>
              <Spinner size="sm" color="current" />
              <span>Mengirim...</span>
            </>
          ) : (
            <>
              <Send className="size-4" />
              <span>Kirim Tautan</span>
            </>
          )}
        </Button>
      </form>
    </div>
  );
}
