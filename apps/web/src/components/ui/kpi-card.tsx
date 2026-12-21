import { Card } from "@heroui/react";
import type { LucideIcon } from "lucide-react";

export type KpiTone = "default" | "accent" | "success" | "warning" | "danger";

interface KpiCardProps {
  label: string;
  value: string;
  hint?: string;
  icon: LucideIcon;
  tone?: KpiTone;
}

const VALUE_TONE_CLASSES: Record<KpiTone, string> = {
  default: "text-foreground",
  accent: "text-accent-soft-foreground",
  success: "text-success",
  warning: "text-warning",
  danger: "text-danger",
};

const ICON_TONE_CLASSES: Record<KpiTone, string> = {
  default: "bg-default text-default-foreground",
  accent: "bg-accent-soft text-accent-soft-foreground",
  success: "bg-success-soft text-success-soft-foreground",
  warning: "bg-warning-soft text-warning-soft-foreground",
  danger: "bg-danger-soft text-danger-soft-foreground",
};

export function KpiCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = "default",
}: KpiCardProps) {
  return (
    <Card className="justify-between gap-4">
      <Card.Header className="flex-row items-start justify-between gap-3">
        <div className="flex min-w-0 flex-col gap-0.5">
          <Card.Title className="truncate text-sm font-medium">
            {label}
          </Card.Title>
          {hint && (
            <Card.Description className="truncate text-xs">
              {hint}
            </Card.Description>
          )}
        </div>
        <span
          aria-hidden="true"
          className={`flex size-9 shrink-0 items-center justify-center rounded-xl ${ICON_TONE_CLASSES[tone]}`}
        >
          <Icon className="size-4" />
        </span>
      </Card.Header>

      <Card.Footer>
        <div
          className={`font-mono-num min-w-0 truncate text-xl font-semibold tracking-tight sm:text-2xl ${VALUE_TONE_CLASSES[tone]}`}
        >
          {value}
        </div>
      </Card.Footer>
    </Card>
  );
}
