export function PanelBackground() {
  return (
    <div
      className="pointer-events-none absolute inset-0 overflow-hidden"
      aria-hidden="true"
    >
      <div className="absolute inset-5 hidden rounded-4xl border border-foreground/6 sm:block">
        <span className="font-mono-num absolute -top-2.5 -left-1.5 text-xs text-muted/60 select-none">
          +
        </span>
        <span className="font-mono-num absolute -top-2.5 -right-1.5 text-xs text-muted/60 select-none">
          +
        </span>
        <span className="font-mono-num absolute -bottom-2.5 -left-1.5 text-xs text-muted/60 select-none">
          +
        </span>
        <span className="font-mono-num absolute -right-1.5 -bottom-2.5 text-xs text-muted/60 select-none">
          +
        </span>
      </div>

      <div className="absolute -top-24 -right-20 size-80 rounded-full bg-accent/15 blur-3xl dark:bg-accent/10" />
      <div className="absolute -bottom-28 -left-16 size-96 rounded-full bg-accent/12 blur-3xl dark:bg-accent/8" />
    </div>
  );
}
