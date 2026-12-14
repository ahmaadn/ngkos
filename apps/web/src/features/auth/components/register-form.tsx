import { useState, type FormEvent } from "react";
import {
  Alert,
  Button,
  Chip,
  FieldError,
  Input,
  InputGroup,
  Label,
  Spinner,
  TextField,
} from "@heroui/react";
import { Eye, EyeOff, Sparkles, UserPlus } from "lucide-react";
import { useRegister } from "@/features/auth/api/use-register";
import { registerSchema } from "@/features/auth/schemas";

export interface RegisterFormProps {
  onSuccess?: () => void;
}

export function RegisterForm({ onSuccess }: RegisterFormProps) {
  const register = useRegister();

  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirmPassword, setConfirmPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [showConfirmPassword, setShowConfirmPassword] = useState(false);

  const [nameError, setNameError] = useState<string | null>(null);
  const [emailError, setEmailError] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [confirmPasswordError, setConfirmPasswordError] = useState<
    string | null
  >(null);
  const [formError, setFormError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);
    setNameError(null);
    setEmailError(null);
    setPasswordError(null);
    setConfirmPasswordError(null);

    const parsed = registerSchema.safeParse({
      name,
      email,
      password,
      confirmPassword,
    });

    if (!parsed.success) {
      for (const issue of parsed.error.issues) {
        const field = issue.path[0];
        if (field === "name") setNameError(issue.message);
        if (field === "email") setEmailError(issue.message);
        if (field === "password") setPasswordError(issue.message);
        if (field === "confirmPassword") setConfirmPasswordError(issue.message);
      }
      return;
    }

    try {
      await register.mutateAsync({
        name: parsed.data.name,
        email: parsed.data.email,
        password: parsed.data.password,
      });
      onSuccess?.();
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Gagal mendaftarkan akun."
      );
    }
  };

  return (
    <div className="flex flex-col gap-5">
      <div>
        <Chip size="sm" color="warning" variant="soft" className="mb-2.5">
          <Sparkles className="size-3.5" />
          <span>Onboarding Akun Pertama</span>
        </Chip>
        <h1 className="font-heading text-2xl font-bold tracking-tight text-foreground">
          Buat Akun Ngkos
        </h1>
        <p className="mt-1 text-sm text-muted">
          Belum ada akun terdaftar. Daftarkan akun utama untuk mulai mencatat
          keuanganmu.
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
          isInvalid={Boolean(nameError)}
          value={name}
          onChange={(val) => {
            setName(val);
            if (nameError) setNameError(null);
          }}
          name="name"
          autoComplete="name"
        >
          <Label className="text-xs font-semibold">Nama Lengkap</Label>
          <Input placeholder="Nama kamu" variant="secondary" />
          <FieldError>{nameError}</FieldError>
        </TextField>

        <TextField
          isRequired
          isInvalid={Boolean(emailError)}
          value={email}
          onChange={(val) => {
            setEmail(val);
            if (emailError) setEmailError(null);
          }}
          type="email"
          name="email"
          autoComplete="email"
        >
          <Label className="text-xs font-semibold">Email</Label>
          <Input placeholder="nama@email.com" variant="secondary" />
          <FieldError>{emailError}</FieldError>
        </TextField>

        <TextField
          isRequired
          isInvalid={Boolean(passwordError)}
          value={password}
          onChange={(val) => {
            setPassword(val);
            if (passwordError) setPasswordError(null);
          }}
          name="password"
          autoComplete="new-password"
        >
          <Label className="text-xs font-semibold">Kata Sandi</Label>
          <InputGroup variant="secondary">
            <InputGroup.Input
              type={showPassword ? "text" : "password"}
              placeholder="Minimal 8 karakter"
            />
            <InputGroup.Suffix className="pr-1">
              <Button
                isIconOnly
                type="button"
                variant="ghost"
                size="sm"
                aria-label={
                  showPassword
                    ? "Sembunyikan kata sandi"
                    : "Lihat kata sandi"
                }
                onPress={() => setShowPassword((prev) => !prev)}
                className="text-muted hover:text-foreground"
              >
                {showPassword ? (
                  <EyeOff className="size-4" />
                ) : (
                  <Eye className="size-4" />
                )}
              </Button>
            </InputGroup.Suffix>
          </InputGroup>
          <FieldError>{passwordError}</FieldError>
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
          <Label className="text-xs font-semibold">Konfirmasi Kata Sandi</Label>
          <InputGroup variant="secondary">
            <InputGroup.Input
              type={showConfirmPassword ? "text" : "password"}
              placeholder="Ulangi kata sandi"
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
                className="text-muted hover:text-foreground"
              >
                {showConfirmPassword ? (
                  <EyeOff className="size-4" />
                ) : (
                  <Eye className="size-4" />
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
          isDisabled={register.isPending}
          className="mt-1 font-semibold"
        >
          {register.isPending ? (
            <>
              <Spinner size="sm" color="current" />
              <span>Membuat Akun...</span>
            </>
          ) : (
            <>
              <UserPlus className="size-4" />
              <span>Daftar & Mulai</span>
            </>
          )}
        </Button>
      </form>
    </div>
  );
}
