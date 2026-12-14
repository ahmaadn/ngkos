import { Card, EmptyState } from "@heroui/react";
import { PiggyBank } from "lucide-react";
import { useSavings } from "@/features/savings/api/use-savings";
import { formatRupiah } from "@/lib/format";

export function SavingsOverview() {
  const { data: goals = [] } = useSavings();

  return (
    <Card className="border border-separator/80">
      <Card.Header>
        <Card.Title className="text-base font-semibold">Tabungan</Card.Title>
      </Card.Header>
      <Card.Content>
        {goals.length === 0 ? (
          <EmptyState>
            <PiggyBank className="size-8 text-muted" />
            <p className="text-sm text-muted">
              Belum ada target tabungan yang dicatat.
            </p>
          </EmptyState>
        ) : (
          <div className="flex flex-col gap-2">
            {goals.map((goal) => (
              <div
                key={goal.id}
                className="flex items-center justify-between text-sm"
              >
                <span>{goal.name}</span>
                <span className="font-mono">
                  {formatRupiah(goal.currentAmount)} /{" "}
                  {formatRupiah(goal.targetAmount)}
                </span>
              </div>
            ))}
          </div>
        )}
      </Card.Content>
    </Card>
  );
}
