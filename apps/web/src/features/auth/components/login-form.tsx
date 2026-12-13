import { useState, type FormEvent } from "react";
import {
  Alert,
  Button,
  Card,
  Input,
  Label,
  Spinner,
  TextField,
} from "@heroui/react";
import { LogIn } from "lucide-react";
import { useLogin } from "@/features/auth/api/use-login";
import { loginSchema } from "@/features/auth/schemas";

export interface LoginFormProps {
  onSuccess?: () => void;
}

export function LoginForm({ onSuccess }: LoginFormProps) {
  const login = useLogin();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [formError, setFormError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setFormError(null);

    const parsed = loginSchema.safeParse({ email, password });
    if (!parsed.success) {
      const firstIssue = parsed.error.issues[0];
      setFormError(firstIssue?.message ?? "Data login tidak valid.");
      return;
    }

    try {
      await login.mutateAsync(parsed.data);
      onSuccess?.();
    } catch (err) {
      setFormError(
        err instanceof Error ? err.message : "Gagal masuk ke akun."
      );
    }
  };

  return (
    <Card className="w-full max-w-md border border-separator/80 shadow-sm">
      <Card.Header className="flex flex-col gap-1 pb-2">
        <Card.Title className="text-lg font-semibold">Masuk ke ngkos</Card.Title>
        <Card.Description>
          Sinkronkan buku kas dan catatan keuangan Anda.
        </Card.Description>
      </Card.Header>
      <Card.Content>
        <form onSubmit={handleSubmit} className="flex flex-col gap-4">
          {formError && (
            <Alert status="danger">
              <Alert.Content>
                <Alert.Description>{formError}</Alert.Description>
              </Alert.Content>
            </Alert>
          )}

          <TextField
            isRequired
            value={email}
            onChange={setEmail}
            type="email"
            autoComplete="email"
          >
            <Label>Email</Label>
            <Input placeholder="nama@email.com" />
          </TextField>

          <TextField
            isRequired
            value={password}
            onChange={setPassword}
            type="password"
            autoComplete="current-password"
          >
            <Label>Kata Sandi</Label>
            <Input placeholder="Minimal 6 karakter" />
          </TextField>

          <Button
            type="submit"
            variant="primary"
            fullWidth
            isDisabled={login.isPending}
          >
            {login.isPending ? (
              <Spinner size="sm" color="current" />
            ) : (
              <LogIn className="size-4" />
            )}
            <span>Masuk</span>
          </Button>
        </form>
      </Card.Content>
    </Card>
  );
}
