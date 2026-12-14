export function LoginBrandPanel() {
  return (
    <aside className="relative hidden flex-col justify-between overflow-hidden bg-accent p-8 text-accent-foreground md:flex lg:p-12">
      <div
        className="panel-dots pointer-events-none absolute inset-0"
        aria-hidden="true"
      />

      <div className="relative z-10 flex items-center gap-2.5">
        <span className="text-2xl font-extrabold tracking-tight text-accent-foreground">
          ngkos
        </span>
      </div>

      <div className="relative z-10 max-w-md">
        <h2 className="text-2xl leading-snug font-bold tracking-tight text-accent-foreground lg:text-3xl">
          Keuangan kos rapi, tenang sampai akhir bulan.
        </h2>
        <p className="mt-2.5 text-sm leading-relaxed text-accent-foreground/75">
          Catat pemasukan, pengeluaran harian, dan tagihan bulananmu dalam satu
          ruang kerja yang ringkas.
        </p>
      </div>
    </aside>
  );
}
