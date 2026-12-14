import { z } from "zod";

export const transactionSchema = z
  .object({
    type: z.enum(["income", "expense", "transfer"]),
    amount: z.number().int().positive("Nominal harus lebih dari 0."),
    account_id: z.number().int().positive("Akun wajib dipilih."),
    to_account_id: z.number().int().positive().nullable(),
    category_id: z.number().int().positive().nullable(),
    transaction_date: z
      .string()
      .regex(/^\d{4}-\d{2}-\d{2}$/, "Format tanggal harus YYYY-MM-DD."),
    note: z.string().trim().default(""),
  })
  .superRefine((data, ctx) => {
    if (data.type === "transfer") {
      if (!data.to_account_id) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["to_account_id"],
          message: "Akun tujuan transfer wajib dipilih.",
        });
      } else if (data.to_account_id === data.account_id) {
        ctx.addIssue({
          code: z.ZodIssueCode.custom,
          path: ["to_account_id"],
          message: "Akun tujuan tidak boleh sama dengan akun asal.",
        });
      }
    } else if (!data.category_id) {
      ctx.addIssue({
        code: z.ZodIssueCode.custom,
        path: ["category_id"],
        message: "Kategori wajib dipilih.",
      });
    }
  });

export type TransactionFormValues = z.infer<typeof transactionSchema>;
