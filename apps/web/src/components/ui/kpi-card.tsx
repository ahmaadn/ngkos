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
    <Card>
      <Card.Content className="flex-row items-start justify-between gap-3 pb-1">
        <div
          className={`font-mono-num text-xl font-semibold tracking-tight sm:text-2xl ${VALUE_TONE_CLASSES[tone]}`}
        >
          {value}
        </div>
        <span
          aria-hidden="true"
          className={`flex size-8 shrink-0 items-center justify-center rounded-lg ${ICON_TONE_CLASSES[tone]}`}
        >
          <Icon className="size-4" />
        </span>
      </Card.Content>
      <Card.Header className="gap-0.5 pt-0">
        <Card.Title className="text-sm font-medium">{label}</Card.Title>
        {hint && <Card.Description className="text-xs">{hint}</Card.Description>}
      </Card.Header>
    </Card>
  );
}
