import type { ReactNode } from "react";
import { cn } from "@/lib/utils";

export type BrandPanelVariant = "accent" | "surface";

export interface BrandPanelProps {
  variant?: BrandPanelVariant;
  brandName?: string;
  title?: ReactNode;
  description?: ReactNode;
  showDots?: boolean;
  headerExtra?: ReactNode;
  footerExtra?: ReactNode;
  className?: string;
}

const VARIANT_CLASSES: Record<BrandPanelVariant, string> = {
  accent: "bg-accent text-accent-foreground",
  surface: "border-r border-border bg-surface-secondary text-foreground",
};

export function BrandPanel({
  variant = "accent",
  brandName = "ngkos",
  title = "Keuangan kos rapi, tenang sampai akhir bulan.",
  description = "Catat pemasukan, pengeluaran harian, dan tagihan bulananmu dalam satu ruang kerja yang ringkas.",
  showDots = true,
  headerExtra,
  footerExtra,
  className,
}: BrandPanelProps) {
  const isAccent = variant === "accent";

  return (
    <aside
      className={cn(
        "relative hidden flex-col justify-between overflow-hidden p-8 md:flex lg:p-12",
        VARIANT_CLASSES[variant],
        className
      )}
    >
      {showDots && (
        <div
          className="panel-dots pointer-events-none absolute inset-0"
          aria-hidden="true"
        />
      )}

      <div className="relative z-10 flex items-center justify-between gap-2.5">
        <span
          className={cn(
            "text-2xl font-extrabold tracking-tight",
            isAccent ? "text-accent-foreground" : "text-foreground"
          )}
        >
          {brandName}
        </span>
        {headerExtra}
      </div>

      <div className="relative z-10 max-w-md">
        <h2
          className={cn(
            "text-2xl leading-snug font-bold tracking-tight lg:text-3xl",
            isAccent ? "text-accent-foreground" : "text-foreground"
          )}
        >
          {title}
        </h2>
        <p
          className={cn(
            "mt-2.5 text-sm leading-relaxed",
            isAccent ? "text-accent-foreground/75" : "text-muted"
          )}
        >
          {description}
        </p>
        {footerExtra}
      </div>
    </aside>
  );
}
