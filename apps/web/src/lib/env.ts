import { z } from "zod";

const envSchema = z.object({
  VITE_API_BASE_URL: z
    .string()
    .url()
    .default("http://localhost:8000/api/v1"),
  VITE_STORAGE_MODE: z.enum(["local", "api"]).default("local"),
});

export type AppEnv = z.infer<typeof envSchema>;

function parseEnv(): AppEnv {
  const raw = {
    VITE_API_BASE_URL: import.meta.env.VITE_API_BASE_URL || undefined,
    VITE_STORAGE_MODE: import.meta.env.VITE_STORAGE_MODE || undefined,
  };

  const result = envSchema.safeParse(raw);
  if (!result.success) {
    console.error("Konfigurasi environment tidak valid:", result.error.format());
    throw new Error("Variabel environment aplikasi tidak valid.");
  }

  return result.data;
}

export const env = parseEnv();
