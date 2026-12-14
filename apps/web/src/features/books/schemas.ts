import { z } from "zod";

export const bookSchema = z.object({
  name: z.string().trim().min(1, "Nama buku wajib diisi.").max(60),
  slug: z.string().trim().optional(),
  color: z.enum(["blue", "emerald", "violet", "amber", "rose"]).optional(),
});

export type BookFormValues = z.infer<typeof bookSchema>;
