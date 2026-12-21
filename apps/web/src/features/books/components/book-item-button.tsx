import type { ReactNode } from "react";
import { Button } from "@heroui/react";
import { ArrowRight, ChevronsUpDown } from "lucide-react";
import { getBookInitials } from "@/features/books/utils/book-helpers";
import { BOOK_COLOR_STYLES } from "@/lib/constants";
import type { Book } from "@/lib/types";
import { cn } from "@/lib/utils";

export type BookItemVariant = "card" | "switcher";

export interface BookItemButtonProps {
  book: Book;
  variant?: BookItemVariant;
  badge?: ReactNode;
  trailingIcon?: ReactNode;
  showSlug?: boolean;
  collapsed?: boolean;
  isDisabled?: boolean;
  onClick?: () => void;
  ariaLabel?: string;
  className?: string;
  badgeClassName?: string;
}

export function BookItemButton({
  book,
  variant = "card",
  badge,
  trailingIcon,
  showSlug = true,
  collapsed = false,
  isDisabled = false,
  onClick,
  ariaLabel,
  className,
  badgeClassName,
}: BookItemButtonProps) {
  const colorStyle = BOOK_COLOR_STYLES[book.color] ?? BOOK_COLOR_STYLES.blue;
  const isSwitcher = variant === "switcher";

  const content = (
    <>
      <span
        className={cn(
          "flex size-8 shrink-0 items-center justify-center font-mono-num text-xs font-bold rounded-xl",

          colorStyle.badgeClass,
          badgeClassName
        )}
      >
        {getBookInitials(book.name)}
      </span>
      <span
        aria-hidden={isSwitcher && collapsed}
        className={cn(
          "min-w-0 flex-1 whitespace-nowrap",
          isSwitcher && "transition-opacity duration-150",
          isSwitcher && collapsed ? "opacity-0" : "opacity-100"
        )}
      >
        <span className="flex items-center gap-1.5">
          <span
            className={cn(
              "truncate text-sm font-semibold text-foreground",
              isSwitcher && "leading-tight"
            )}
          >
            {book.name}
          </span>
          {badge}
        </span>
        {showSlug && (
          <span
            className={cn(
              "block truncate text-xs text-muted",
              isSwitcher && "leading-tight"
            )}
          >
            {book.slug}
          </span>
        )}
      </span>
      {trailingIcon !== undefined ? (
        trailingIcon
      ) : isSwitcher ? (
        <ChevronsUpDown
          aria-hidden={collapsed}
          className={cn(
            "size-4 shrink-0 text-muted transition-opacity duration-150",
            collapsed ? "opacity-0" : "opacity-100"
          )}
        />
      ) : (
        <ArrowRight className="size-4 shrink-0 text-muted transition-transform group-hover:translate-x-0.5 group-hover:text-foreground" />
      )}
    </>
  );

  if (isSwitcher) {
    return (
      <Button
        variant="ghost"
        isDisabled={isDisabled}
        aria-label={ariaLabel ?? `Pilih buku aktif: ${book.name}`}
        onPress={onClick}
        className={cn(
          "h-auto w-full cursor-pointer justify-start gap-2.5 overflow-hidden whitespace-nowrap rounded-xl px-1 py-1.5 text-left hover:bg-default/60 active:scale-100 active:transform-none data-[pressed=true]:scale-100 data-[pressed=true]:transform-none data-[pressed=true]:bg-default/70",
          className
        )}
      >
        {content}
      </Button>
    );
  }

  return (
    <button
      type="button"
      disabled={isDisabled}
      aria-label={ariaLabel}
      onClick={onClick}
      className={cn(
        "cursor-pointer group flex min-h-16 w-full items-center gap-3 rounded-2xl border border-border/80 bg-surface-secondary/60 px-3.5 py-3 text-left transition-colors hover:border-accent/60 hover:bg-surface-secondary disabled:opacity-60",
        className
      )}
    >
      {content}
    </button>
  );
}
