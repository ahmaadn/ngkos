import { Input, Label, TextField } from "@heroui/react";
import { BOOK_COLOR_STYLES } from "@/lib/constants";
import type { BookColor } from "@/lib/types";

const BOOK_COLOR_OPTIONS = Object.entries(BOOK_COLOR_STYLES) as [
  BookColor,
  { label: string; badgeClass: string },
][];

export interface BookFormFieldsProps {
  name: string;
  onNameChange: (value: string) => void;
  slug: string;
  onSlugChange: (value: string) => void;
  color: BookColor;
  onColorChange: (color: BookColor) => void;
  autoFocus?: boolean;
}

export function BookFormFields({
  name,
  onNameChange,
  slug,
  onSlugChange,
  color,
  onColorChange,
  autoFocus = false,
}: BookFormFieldsProps) {
  return (
    <>
      <TextField
        fullWidth
        isRequired
        name="bookName"
        value={name}
        onChange={onNameChange}
      >
        <Label>Nama Buku</Label>
        <Input
          variant="secondary"
          placeholder="cth: Buku Kos, Tabungan, Usaha"
          autoFocus={autoFocus}
        />
      </TextField>

      <TextField
        fullWidth
        name="bookSlug"
        value={slug}
        onChange={onSlugChange}
      >
        <Label>Label / Subjudul (opsional)</Label>
        <Input variant="secondary" placeholder="cth: pribadi, kos-2026" />
      </TextField>

      <div className="flex flex-col gap-1.5">
        <span className="text-xs font-medium text-foreground">Warna Ikon</span>
        <div className="flex flex-wrap gap-2">
          {BOOK_COLOR_OPTIONS.map(([colorKey, style]) => {
            const active = color === colorKey;
            return (
              <button
                key={colorKey}
                type="button"
                onClick={() => onColorChange(colorKey)}
                className={`flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                  active
                    ? "border-foreground bg-default text-foreground"
                    : "border-separator bg-surface text-muted hover:text-foreground"
                }`}
              >
                <span className={`size-3 rounded-full ${style.badgeClass}`} />
                <span>{style.label}</span>
              </button>
            );
          })}
        </div>
      </div>
    </>
  );
}
