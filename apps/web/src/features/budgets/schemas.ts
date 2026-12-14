import { z } from "zod";

export const budgetSchema = z.object({
  category_id: z.number().int().positive("Kategori wajib dipilih."),
  month: z.string().regex(/^\d{4}-\d{2}$/, "Format bulan harus YYYY-MM."),
  limit_amount: z.number().int().positive("Batas anggaran harus lebih dari 0."),
});

export type BudgetFormValues = z.infer<typeof budgetSchema>;
