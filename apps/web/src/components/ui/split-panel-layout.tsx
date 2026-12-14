import type { ReactNode } from "react";
import { Button } from "@heroui/react";
import { Moon, Sun } from "lucide-react";
import { BrandPanel, type BrandPanelProps } from "@/components/ui/brand-panel";
import { PanelBackground } from "@/components/ui/panel-background";
import { useAppStore } from "@/lib/app-store";
import { cn } from "@/lib/utils";

export type SplitPanelVariant = "default" | "plain" | "compact";
export type SplitPanelContentWidth = "sm" | "md" | "lg" | "full";

export interface SplitPanelLayoutProps {
  children: ReactNode;
  variant?: SplitPanelVariant;
  contentWidth?: SplitPanelContentWidth;
  showBackground?: boolean;
  background?: ReactNode;
  showThemeToggle?: boolean;
  mobileBrandName?: string;
  brandPanelProps?: BrandPanelProps;
  leftPanel?: ReactNode;
  rightHeaderExtra?: ReactNode;
  className?: string;
  rightPanelClassName?: string;
  contentClassName?: string;
}

const CONTENT_WIDTH_CLASSES: Record<SplitPanelContentWidth, string> = {
  sm: "max-w-95",
  md: "max-w-md",
  lg: "max-w-lg",
  full: "max-w-none",
};

const CONTENT_PADDING_CLASSES: Record<SplitPanelVariant, string> = {
  default: "px-6 py-10 sm:px-10",
  plain: "px-6 py-10 sm:px-10",
  compact: "px-5 py-6 sm:px-8",
};

export function SplitPanelLayout({
  children,
  variant = "default",
  contentWidth = "sm",
  showBackground,
  background,
  showThemeToggle = true,
  mobileBrandName,
  brandPanelProps,
  leftPanel,
  rightHeaderExtra,
  className,
  rightPanelClassName,
  contentClassName,
}: SplitPanelLayoutProps) {
  const theme = useAppStore((s) => s.theme);
  const toggleTheme = useAppStore((s) => s.toggleTheme);

  const shouldShowBackground = showBackground ?? variant !== "plain";
  const resolvedBrandName =
    mobileBrandName ?? brandPanelProps?.brandName ?? "ngkos";
  const ThemeIcon = theme === "dark" ? Sun : Moon;

  return (
    <div
      className={cn(
        "grid min-h-screen grid-cols-1 bg-background text-foreground md:grid-cols-2",
        className
      )}
    >
      {leftPanel ?? <BrandPanel {...brandPanelProps} />}

      <main
        className={cn(
          "relative flex flex-col justify-between overflow-hidden bg-surface text-surface-foreground",
          rightPanelClassName
        )}
      >
        {shouldShowBackground && (background ?? <PanelBackground />)}

        <div className="relative z-10 flex items-center justify-between px-5 py-3 md:hidden">
          <div className="flex items-center gap-2">
            <span className="text-2xl font-extrabold tracking-tight">
              {resolvedBrandName}
            </span>
          </div>

          <div className="flex items-center gap-2">
            {rightHeaderExtra}
            {showThemeToggle && (
              <Button
                type="button"
                isIconOnly
                size="sm"
                variant="tertiary"
                aria-label="Ganti tema terang atau gelap"
                onPress={toggleTheme}
                className="border border-border/70"
              >
                <ThemeIcon className="size-4" />
              </Button>
            )}
          </div>
        </div>

        {(showThemeToggle || rightHeaderExtra) && (
          <div className="absolute top-6 right-6 z-20 hidden items-center gap-2 md:flex">
            {rightHeaderExtra}
            {showThemeToggle && (
              <Button
                type="button"
                isIconOnly
                size="sm"
                variant="tertiary"
                aria-label="Ganti tema terang atau gelap"
                onPress={toggleTheme}
                className="border border-border/70"
              >
                <ThemeIcon className="size-4" />
              </Button>
            )}
          </div>
        )}

        <div
          className={cn(
            "relative z-10 flex flex-1 flex-col justify-center",
            CONTENT_PADDING_CLASSES[variant]
          )}
        >
          <div
            className={cn(
              "mx-auto w-full",
              CONTENT_WIDTH_CLASSES[contentWidth],
              contentClassName
            )}
          >
            {children}
          </div>
        </div>
      </main>
    </div>
  );
}
