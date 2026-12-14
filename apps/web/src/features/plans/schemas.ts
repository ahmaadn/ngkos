import { z } from "zod";

export const planGroupSchema = z.object({
  name: z.string().trim().min(1, "Nama grup rencana wajib diisi."),
  description: z.string().trim().default(""),
  target_month: z
    .string()
    .regex(/^\d{4}-\d{2}$/, "Format bulan harus YYYY-MM.")
    .nullable()
    .optional(),
});

export const planSchema = z.object({
  name: z.string().trim().min(1, "Nama barang/rencana wajib diisi."),
  quantity: z.number().int().positive("Jumlah minimal 1."),
  min_budget: z.number().int().min(0, "Budget minimum tidak boleh negatif."),
  max_budget: z.number().int().min(0).nullable(),
  priority: z.enum(["low", "medium", "high"]),
});

export type PlanGroupFormValues = z.infer<typeof planGroupSchema>;
export type PlanFormValues = z.infer<typeof planSchema>;
