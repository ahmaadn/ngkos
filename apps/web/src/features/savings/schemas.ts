import { z } from "zod";

export const savingsGoalSchema = z.object({
  name: z.string().trim().min(1, "Nama target tabungan wajib diisi."),
  targetAmount: z.number().int().positive("Target nominal harus lebih dari 0."),
  currentAmount: z.number().int().min(0).default(0),
});

export type SavingsGoalValues = z.infer<typeof savingsGoalSchema>;
