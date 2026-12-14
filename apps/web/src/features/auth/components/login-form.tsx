import { useState, type FormEvent, type KeyboardEvent } from "react";
import { Link } from "react-router";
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
import { Check, Eye, EyeOff, LogIn } from "lucide-react";
import { useLogin } from "@/features/auth/api/use-login";
import { loginSchema } from "@/features/auth/schemas";

export interface LoginFormProps {
  onSuccess?: () => void;
}

export function LoginForm({ onSuccess }: LoginFormProps) {
  const login = useLogin();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [capsLockActive, setCapsLockActive] = useState(false);
  const [emailError, setEmailError] = useState<string | null>(null);
  const [passwordError, setPasswordError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const [loginSuccessEmail, setLoginSuccessEmail] = useState<string | null>(
    null
  );

  const validateEmailField = (value: string, showEmpty = false): boolean => {
    const trimmed = value.trim();
    if (!trimmed) {
      setEmailError(showEmpty ? "Email wajib diisi." : null);
      return false;
    }
    const result = loginSchema.shape.email.safeParse(trimmed);
    if (!result.success) {
      setEmailError(
        result.error.issues[0]?.message ?? "Format email belum valid."
      );
      return false;
    }
    setEmailError(null);
    return true;
  };

  const handlePasswordKeyEvent = (e: KeyboardEvent<HTMLInputElement>) => {
    if (typeof e.getModifierState === "function") {
      setCapsLockActive(e.getModifierState("CapsLock"));
    }
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const isEmailValid = validateEmailField(email, true);
    const passwordResult = loginSchema.shape.password.safeParse(password);
    if (!passwordResult.success) {
      setPasswordError(
        passwordResult.error.issues[0]?.message ?? "Kata sandi belum valid."
      );
    } else {
      setPasswordError(null);
    }

    if (!isEmailValid || !passwordResult.success) return;

    const parsed = loginSchema.safeParse({ email, password });
    if (!parsed.success) return;

    try {
      await login.mutateAsync(parsed.data);
      if (onSuccess) {
        onSuccess();
      } else {
        setLoginSuccessEmail(parsed.data.email);
      }
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Gagal masuk ke akun."
      );
    }
  };

  return (
    <>
      {loginSuccessEmail ? (
          <div className="py-6 text-center">
            <div className="mx-auto mb-3.5 flex size-12 items-center justify-center rounded-3xl bg-accent text-accent-foreground shadow-sm">
              <Check className="size-6 stroke-[2.5]" />
            </div>
            <h2 className="text-lg font-bold text-foreground">
              Selamat datang kembali
            </h2>
            <p className="mx-auto mt-1 max-w-xs text-xs text-muted sm:text-sm">
              Masuk sebagai {loginSuccessEmail}. Dasbor keuangan pribadimu siap
              digunakan.
            </p>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              className="mt-5"
              onPress={() => {
                setLoginSuccessEmail(null);
                setPassword("");
              }}
            >
              Kembali ke Login
            </Button>
          </div>
        ) : (
          <div>
            <div className="mb-5">
              <h1 className="text-xl font-bold tracking-tight text-foreground">
                Masuk ke ngkos
              </h1>
              <p className="mt-0.5 text-xs text-muted sm:text-[13px]">
                Masukkan email dan kata sandi akun pribadimu.
              </p>
            </div>

            <form onSubmit={handleSubmit} noValidate className="space-y-3.5">
              {formError && (
                <Alert status="danger">
                  <Alert.Content>
                    <Alert.Description className="text-xs">
                      {formError}
                    </Alert.Description>
                  </Alert.Content>
                </Alert>
              )}

              <TextField
                isRequired
                isInvalid={Boolean(emailError)}
                value={email}
                onChange={(val) => {
                  setEmail(val);
                  if (emailError) validateEmailField(val, false);
                }}
                onBlur={() => validateEmailField(email, false)}
                type="email"
                autoComplete="email"
                name="email"
                variant="secondary"
              >
                <Label className="text-xs font-semibold">Email</Label>
                <Input placeholder="nama@email.com" />
                <FieldError>{emailError}</FieldError>
              </TextField>

              <div className="space-y-1">
                <TextField
                  isRequired
                  isInvalid={Boolean(passwordError)}
                  value={password}
                  onChange={(val) => {
                    setPassword(val);
                    if (passwordError && val.length >= 6) {
                      setPasswordError(null);
                    }
                  }}
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  name="password"
                >
                  <div className="flex items-center justify-between">
                    <Label className="text-xs font-semibold">Kata Sandi</Label>
                    <Link
                      to="/forgot-password"
                      state={{ defaultEmail: email }}
                      className="text-xs font-semibold text-link transition-colors hover:underline"
                    >
                      Lupa sandi?
                    </Link>
                  </div>
                  <InputGroup variant="secondary">
                    <InputGroup.Input
                      placeholder="Masukkan kata sandi"
                      onKeyUp={handlePasswordKeyEvent}
                      onKeyDown={handlePasswordKeyEvent}
                    />
                    <InputGroup.Suffix>
                      <Button
                        type="button"
                        isIconOnly
                        size="sm"
                        variant="ghost"
                        aria-label={
                          showPassword
                            ? "Sembunyikan kata sandi"
                            : "Tampilkan kata sandi"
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

                {capsLockActive && (
                  <p className="text-right text-[11px] font-semibold text-warning">
                    Caps Lock aktif
                  </p>
                )}
              </div>

              <Button
                type="submit"
                variant="primary"
                fullWidth
                isDisabled={login.isPending}
                className="mt-1 font-semibold"
              >
                {login.isPending ? (
                  <Spinner size="sm" color="current" />
                ) : (
                  <LogIn className="size-4" />
                )}
                <span>{login.isPending ? "Memproses..." : "Masuk"}</span>
              </Button>
            </form>
          </div>
        )}
    </>
  );
}
