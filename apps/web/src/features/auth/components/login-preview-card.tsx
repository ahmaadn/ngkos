import { useState } from "react";
import { Chip, Meter, Surface, Tabs } from "@heroui/react";
import { cn } from "@/lib/utils";

type PreviewTab = "budget" | "bills";

interface PreviewItem {
  name: string;
  meta: string;
  pct: number;
  color: "accent" | "default" | "success" | "warning";
  metaClassName?: string;
}

const PREVIEW_DATA: Record<PreviewTab, PreviewItem[]> = {
  budget: [
    { name: "Budget Harian", meta: "Rp 45.000/hr", pct: 64, color: "accent" },
    { name: "Makan & Kopi", meta: "Rp 620.000", pct: 72, color: "default" },
    { name: "Dana Cadangan", meta: "Rp 300.000", pct: 48, color: "success" },
  ],
  bills: [
    {
      name: "Sewa Kos",
      meta: "Lunas",
      pct: 100,
      color: "success",
      metaClassName: "text-success",
    },
    {
      name: "Listrik Token",
      meta: "Jatuh tempo 3 hr",
      pct: 80,
      color: "warning",
      metaClassName: "text-warning",
    },
    {
      name: "Wi-Fi Bersama",
      meta: "Rp 75.000",
      pct: 50,
      color: "default",
      metaClassName: "text-muted",
    },
  ],
};

export function LoginPreviewCard() {
  const [activeTab, setActiveTab] = useState<PreviewTab>("budget");
  const items = PREVIEW_DATA[activeTab];

  return (
    <Surface
      variant="default"
      className="relative z-10 my-5 rounded-3xl p-3.5 text-surface-foreground shadow-surface"
    >
      <div className="mb-1 flex items-center justify-between gap-2">
        <span className="text-[11px] font-semibold text-muted">
          Ringkasan bulan ini
        </span>
        <Chip
          size="sm"
          color="accent"
          variant="soft"
          className="font-mono-num h-5 px-1.5 text-[10px] font-semibold"
        >
          Des 2026
        </Chip>
      </div>

      <div className="mb-3">
        <p className="text-[11px] text-muted">Sisa Saldo</p>
        <p className="font-mono-num text-lg font-bold tracking-tight text-foreground">
          Rp 1.450.000
        </p>
      </div>

      <Tabs
        selectedKey={activeTab}
        onSelectionChange={(key) => setActiveTab(String(key) as PreviewTab)}
        className="mb-3"
      >
        <Tabs.ListContainer>
          <Tabs.List
            aria-label="Pratinjau Keuangan"
            className="grid w-full grid-cols-2"
          >
            <Tabs.Tab id="budget" className="text-[11px] font-semibold">
              Budget
              <Tabs.Indicator />
            </Tabs.Tab>
            <Tabs.Tab id="bills" className="text-[11px] font-semibold">
              Tagihan
              <Tabs.Indicator />
            </Tabs.Tab>
          </Tabs.List>
        </Tabs.ListContainer>
      </Tabs>

      <div className="space-y-2.5">
        {items.map((item) => (
          <Meter
            key={`${activeTab}-${item.name}`}
            aria-label={item.name}
            value={item.pct}
            color={item.color}
            size="sm"
            className="w-full gap-1"
          >
            <div className="flex items-center justify-between text-[11px]">
              <span className="font-medium text-foreground">{item.name}</span>
              <span
                className={cn(
                  "font-mono-num text-[10px] font-semibold text-foreground",
                  item.metaClassName
                )}
              >
                {item.meta}
              </span>
            </div>
            <Meter.Track className="h-1.5">
              <Meter.Fill />
            </Meter.Track>
          </Meter>
        ))}
      </div>
    </Surface>
  );
}
