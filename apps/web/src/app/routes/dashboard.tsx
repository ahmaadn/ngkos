import { useState } from "react";
import { PayBillModal } from "@/features/bills/components/pay-bill-modal";
import { DashboardView } from "@/features/dashboard/components/dashboard-view";
import { showToast } from "@/lib/toast";
import type { RecurringBillStatus } from "@/lib/types";

export function DashboardRoute() {
  const [payingBill, setPayingBill] = useState<RecurringBillStatus | null>(
    null
  );

  return (
    <>
      <DashboardView onPayBill={setPayingBill} />
      <PayBillModal
        isOpen={Boolean(payingBill)}
        onOpenChange={(open) => {
          if (!open) setPayingBill(null);
        }}
        billStatus={payingBill}
        onPaid={() => {
          showToast("Pembayaran tagihan berhasil dicatat.");
        }}
      />
    </>
  );
}
