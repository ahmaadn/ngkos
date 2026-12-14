# ngkos Web (`apps/web`)

Frontend web untuk aplikasi manajemen keuangan pribadi **ngkos**, dibangun dengan React 19, TypeScript, Vite, Tailwind CSS v4, HeroUI v3, TanStack Query, React Router v7, Zustand, dan Zod.

## Struktur Project

Project ini menggunakan arsitektur berbasis fitur dengan arah import satu arah (`app → features → components, hooks, lib`):

```text
apps/web/
├── index.html
├── package.json
├── vite.config.ts
├── tsconfig.json / tsconfig.app.json / tsconfig.node.json
├── eslint.config.js
├── .prettierrc
├── .env.example
├── public/
└── src/
    ├── main.tsx
    ├── app/                        # Perakitan aplikasi, bukan logika bisnis
    │   ├── providers.tsx           # QueryClientProvider, RouterProvider, Toast.Provider
    │   ├── router.tsx              # Pohon route + lazy() per halaman
    │   └── routes/                 # Halaman tipis (dashboard.tsx, transactions.tsx, ...)
    ├── features/                   # Satu folder per kemampuan produk
    │   ├── auth/                   # api/, components/, schemas.ts (zod)
    │   ├── transactions/           # api/, components/, hooks/, utils/, schemas.ts
    │   ├── books/
    │   ├── plans/
    │   ├── savings/
    │   ├── budgets/
    │   ├── bills/
    │   ├── accounts/
    │   ├── dashboard/
    │   └── settings/
    ├── components/                 # Dipakai lintas fitur
    │   ├── ui/                     # Primitif & wrapper UI (confirm-dialog, form-select, kpi-card)
    │   └── layout/                 # app-shell.tsx, sidebar.tsx, nav-items.ts
    ├── hooks/                      # Hook generik & query bersama (use-debounce, use-master-data)
    ├── lib/
    │   ├── api/
    │   │   ├── client.ts           # Fetch client + middleware 401
    │   │   └── schema.d.ts         # Tipe OpenAPI (dihasilkan dari openapi.yaml)
    │   ├── storage/                # Abstraksi repository & penyimpanan LocalStorage
    │   ├── app-store.ts            # Zustand global UI state (theme, activeMonth, activeBookId)
    │   ├── constants.ts
    │   ├── download.ts
    │   ├── env.ts                  # Validasi import.meta.env dengan Zod
    │   ├── format.ts               # formatRupiah, formatTanggal, parseAmount, helper tanggal
    │   ├── query-client.ts
    │   ├── query-keys.ts
    │   ├── toast.ts
    │   ├── types.ts
    │   └── utils.ts                # cn()
    ├── styles/globals.css
    └── test/                       # setup.ts, handlers.ts (MSW)
```

## Aturan Arsitektur

1. **Arah import satu arah**: `app → features → components, hooks, lib`. Fitur tidak boleh meng-import fitur lain, dan folder bersama (`components/`, `hooks/`, `lib/`) tidak boleh meng-import `features/` atau `app/`. Jika dua fitur perlu bertemu (misalnya `dashboard` dan `PayBillModal` dari `bills`), rakit di `src/app/routes/`. Aturan ini dipaksa melalui `eslint-plugin-boundaries` (`boundaries/dependencies`).
2. **Tanpa file barrel (`index.ts`)**: Gunakan import path lengkap (`@/features/...`, `@/lib/...`) agar Vite dev server tetap cepat dan asal modul jelas. Pelanggaran dicegah lewat aturan ESLint `no-restricted-imports`.
3. **Halaman tipis**: File di `src/app/routes/` hanya merakit komponen fitur dan mengatur layout. Logika bisnis dan state fitur berada di `src/features/`.
4. **Code-splitting per route**: Setiap route di `src/app/router.tsx` menggunakan `lazy: async () => import(...)`.
5. **Test terkolokasi**: Unit/component test diletakkan di samping kodenya (`*.test.ts` / `*.test.tsx`), sedangkan setup global berada di `src/test/`.
6. **Penamaan**: File `kebab-case`, komponen `PascalCase`, hook `use-xxx.ts`, satu komponen utama per file.
7. **Reuse UI**: Gunakan komponen HeroUI v3 yang ada terlebih dahulu (lihat [`DESIGN.md`](./DESIGN.md)), bungkus atau beri varian bila perlu, dan buat komponen baru hanya jika benar-benar khusus.

## Perintah Pengembangan

Salin `.env.example` menjadi `.env` bila ingin mengubah konfigurasi environment, lalu jalankan perintah dari `apps/web`:

```bash
npm run dev           # Jalankan Vite dev server
npm run build         # Type-check (tsc -b) dan production build
npm run lint          # Cek ESLint + aturan boundary & barrel
npm run format:check  # Cek formatting Prettier
npm test              # Jalankan unit test Vitest
```
