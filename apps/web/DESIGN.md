---
name: ngkos Theme (Base Zinc + Theme Yellow)
library: "@heroui/react"
styles: "@heroui/styles"
modes:
  - light
  - dark
source: "src/styles/globals.css"
---

# ngkos Design System (HeroUI v3 — Base Zinc + Theme Yellow)

Use this file as the visual implementation contract when building `apps/web` with HeroUI v3. It documents the customized Base Zinc + Theme Yellow theme defined in `src/styles/globals.css` on top of `@heroui/styles`. The theme CSS (`src/styles/globals.css`) remains the source of truth.

## Setup

Install `@heroui/react` and import HeroUI after Tailwind CSS:

```css
@import "tailwindcss";
@import "@heroui/styles";
```

Apply the semantic canvas colors at the application root:

```tsx
<body className="bg-background text-foreground">{children}</body>
```

Use `class="light"` or `data-theme="light"` for light mode and `class="dark"` or `data-theme="dark"` for dark mode. The `default` theme is the light theme.

## Design Direction

- Build calm, modern interfaces with a clear content hierarchy.
- Prefer whitespace, typography, and surface levels over decoration.
- Use one strong accent for primary actions and reserve status colors for meaning.
- Compose interfaces from HeroUI components before creating custom primitives.
- Keep interactions accessible, keyboard friendly, and visibly focused.
- Let semantic tokens adapt the interface between light and dark modes.

## Architecture & Component Placement

`apps/web` uses a feature-based architecture with unidirectional imports (`app → features → components, hooks, lib`), enforced by ESLint (`eslint-plugin-boundaries`) and no-barrel rules:

- **`src/components/ui/`**: Shared UI primitives and HeroUI wrappers (`confirm-dialog.tsx`, `form-select.tsx`, `kpi-card.tsx`) reused across features.
- **`src/components/layout/`**: Shared application shell (`app-shell.tsx`, `sidebar.tsx`, `nav-items.ts`) with no imports from `features/`.
- **`src/features/<feature>/components/`**: Feature-specific UI components, modals, and forms. Features must never import other features.
- **`src/app/routes/`**: Thin route pages that compose feature components and layout.
- **`src/lib/utils.ts`**: Provides `cn()` (`clsx` + `tailwind-merge`) for composing conditional Tailwind classes.

Follow the reuse hierarchy: use an existing HeroUI component first, wrap or add variants next, and only build a custom component when the requirement is genuinely specialized.

## Colors

Use semantic HeroUI tokens and Tailwind utilities in product code. Raw values are included for design handoff and visual QA only. Do not branch component code by color mode.

| Role | Tailwind utilities | CSS variables | Light | Dark | Purpose |
| --- | --- | --- | --- | --- | --- |
| Canvas | `bg-background text-foreground` | `--background`, `--foreground` | `oklch(0.985 0.002 285.82)`, `oklch(0.21 0.006 285.89)` | `oklch(0.141 0.005 285.82)`, `oklch(0.985 0.002 285.82)` | Page background and primary content |
| Surface | `bg-surface text-surface-foreground` | `--surface`, `--surface-foreground` | `oklch(1 0 0)` (white), `oklch(0.21 0.006 285.89)` | `oklch(0.21 0.006 285.89)`, `oklch(0.985 0.002 285.82)` | Cards and non-floating containers |
| Secondary surface | `bg-surface-secondary text-surface-secondary-foreground` | `--surface-secondary`, `--surface-secondary-foreground` | `oklch(0.967 0.002 286.38)`, `oklch(0.21 0.006 285.89)` | `oklch(0.255 0.006 286.03)`, `oklch(0.985 0.002 285.82)` | Nested or lower-emphasis regions |
| Tertiary surface | `bg-surface-tertiary text-surface-tertiary-foreground` | `--surface-tertiary`, `--surface-tertiary-foreground` | `oklch(0.945 0.003 286.38)`, `oklch(0.21 0.006 285.89)` | `oklch(0.295 0.006 286.03)`, `oklch(0.985 0.002 285.82)` | Stronger surface separation |
| Overlay | `bg-overlay text-overlay-foreground` | `--overlay`, `--overlay-foreground` | white, foreground | `oklch(0.2103 0.0059 285.89)`, foreground | Popovers, menus, dialogs, and tooltips |
| Backdrop | `bg-backdrop` | `--backdrop` | black at 50% | black at 60% | Content dimming behind overlays |
| Muted content | `text-muted` | `--muted` | `oklch(0.552 0.014 285.94)` | `oklch(0.705 0.015 286.07)` | Supporting text and secondary icons |
| Neutral action | `bg-default text-default-foreground` | `--default`, `--default-foreground` | `oklch(0.94 0.003 286.38)`, `oklch(0.21 0.006 285.89)` | `oklch(0.274 0.006 286.03)`, `oklch(0.985 0.002 285.82)` | Neutral controls and selected states |
| Accent (Primary) | `bg-accent text-accent-foreground` | `--accent`, `--accent-foreground` | `oklch(0.84 0.175 88)`, `oklch(0.21 0.006 285.89)` | `oklch(0.84 0.175 88)`, `oklch(0.18 0.006 285.89)` | Primary actions, active emphasis (Theme Yellow) |
| Accent soft | `bg-accent-soft text-accent-soft-foreground` | `--accent-soft`, `--accent-soft-foreground`, `--accent-soft-hover` | 18% `--accent`, `oklch(0.42 0.105 78)`, 26% `--accent` | 16% `--accent`, `oklch(0.88 0.14 90)`, 24% `--accent` | Subtle highlighted chips, active nav, and soft badges |
| Success | `bg-success text-success-foreground` | `--success`, `--success-foreground` | `oklch(0.7329 0.1935 150.81)`, eclipse | same as light | Positive outcomes and completed states |
| Warning | `bg-warning text-warning-foreground` | `--warning`, `--warning-foreground` | `oklch(0.7819 0.1585 72.33)`, eclipse | `oklch(0.8203 0.1388 76.34)`, eclipse | Caution and attention |
| Danger | `bg-danger text-danger-foreground` | `--danger`, `--danger-foreground` | `oklch(0.6532 0.2328 25.74)`, snow | `oklch(0.594 0.1967 24.63)`, snow | Errors and destructive actions |
| Field | `bg-field text-field-foreground` | `--field-background`, `--field-foreground` | white, eclipse | eclipse, foreground | Inputs and interactive fields |
| Border | `border-border` | `--border` | `oklch(0.90 0.004 286.32)` | `oklch(0.285 0.006 286.03)` | Component boundaries |
| Separator | `border-separator` | `--separator` | `oklch(0.92 0.004 286.32)` | `oklch(0.255 0.006 286.03)` | Quiet structural dividers |
| Focus | `ring-focus` | `--focus` | `oklch(0.75 0.16 84)` | `var(--accent)` | Visible keyboard focus rings |
| Link | `text-link` | `--link` | `oklch(0.48 0.12 80)` | `oklch(0.86 0.16 90)` | Inline links and text actions |

Hover, focus, soft, inverse, and secondary or tertiary border colors are derived with `color-mix()`. Use utilities such as `bg-accent-hover`, `bg-accent-soft`, `text-accent-soft-foreground`, `border-border-secondary`, and `border-separator-secondary` instead of recreating those formulas.

## Typography

The app defines custom font families in `src/styles/globals.css`:

- `--font-sans`: `"Outfit", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif` (body and UI copy)
- `--font-heading`: `"Manrope", "Outfit", -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif` (headings `h1`–`h6`, `.card__title`, `.modal__heading`, `.alert-dialog__heading`, `.drawer__heading`)
- `--font-mono`: `"JetBrains Mono", ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace` (used by `.font-mono-num` with `tabular-nums`)

- Use concise, descriptive headings in sentence case.
- Use `text-foreground` for primary content and `text-muted` for supporting content.
- Keep body copy readable with a comfortable line height and constrained line length.
- Use `.font-mono-num` (tabular numbers) for changing metrics, prices, counters, and aligned numeric data.
- Avoid all-caps labels except for short, established conventions.

## Layout

The spacing base is `--spacing: 0.25rem`, giving the system a 4px rhythm through Tailwind spacing utilities.

- Use consistent Tailwind gaps and padding rather than one-off values.
- Keep related controls and content visually grouped.
- Constrain wide reading layouts and size containers to their content.
- Avoid doubling parent and child padding in the same direction.
- Align sibling cards, controls, labels, and metrics to shared visual anchors.

## Shapes

The base radius is `--radius: 0.25rem` (4px). The field and button radius is `--field-radius: 0.5rem` (8px). `.tabs__tab` and `.tabs__indicator` use `calc(var(--radius) * 1.5)` (6px).

| Utility | Formula | Default value |
| --- | --- | --- |
| `rounded-xs` | `calc(var(--radius) * 0.25)` | 1px |
| `rounded-sm` | `calc(var(--radius) * 0.5)` | 2px |
| `rounded-md` | `calc(var(--radius) * 0.75)` | 3px |
| `rounded-lg` | `calc(var(--radius) * 1)` | 4px |
| `rounded-xl` | `calc(var(--radius) * 1.5)` | 6px |
| `rounded-2xl` | `calc(var(--radius) * 2)` | 8px |
| `rounded-3xl` | `calc(var(--radius) * 3)` | 12px |
| `rounded-4xl` | `calc(var(--radius) * 4)` | 16px |

Use the scale consistently. Inner media and nested surfaces should have a visibly related, usually smaller, radius than their parent.

## Elevation and Depth

- Use `shadow-surface` for cards and raised page content.
- Use `shadow-overlay` for floating layers such as dialogs, menus, and popovers.
- Use `shadow-field` for form controls when the component applies it.
- Dark mode intentionally removes surface and field shadows and gives overlays a subtle inset edge.
- Do not stack custom shadows on HeroUI components that already provide elevation.

## Components

- **Buttons:** Use semantic variants. `primary` is the main action, `secondary` is an alternative, `tertiary` is dismissive or low emphasis, `outline` is a bordered low-emphasis action, `ghost` is an unbordered low-emphasis action, `danger` is destructive, and `danger-soft` is a quieter destructive action. Prefer one primary action per context and reach for an existing variant instead of restyling a button.
- **Cards and surfaces:** Use `Card`, `Surface`, and semantic surface utilities. Create hierarchy with surface levels and spacing before adding borders.
- **Forms:** Use HeroUI field components so background, foreground, placeholder, border, focus, radius, validation, and disabled states stay consistent.
- **Status:** Use success, warning, and danger only for their semantic meanings. Pair color with text or an accessible label.
- **Overlays:** Use HeroUI `Modal`, `Popover`, `Dropdown`, and `Tooltip` components so focus management, dismissal, and keyboard behavior remain accessible.
- **Compound components:** Compose exported parts instead of replacing component behavior with custom divs. Preserve labels, roles, and keyboard interactions.

## Interaction

- Use HeroUI and React Aria states, including `data-hovered`, `data-pressed`, `data-focus-visible`, `data-disabled`, and `data-invalid`.
- Every interactive element needs a visible focus indicator. The default focus color is the accent, with a 2px ring offset.
- The default disabled opacity is `0.5`; disabled controls use a not-allowed cursor.
- Use motion to clarify state changes, not as decoration. Respect reduced-motion preferences.
- Keep icon-only and touch controls large enough to target and give them accessible labels.

## Do

- Use HeroUI components and their documented variants before writing custom primitives.
- Use semantic tokens as implementation handles and raw values only for reference or migration.
- Use the same token in light and dark modes and let CSS resolve the current value.
- Establish hierarchy with content order, spacing, type, and surface level.
- Reserve accent for meaningful emphasis and keep status colors semantic.
- Use separators sparingly; prefer spacing for ordinary grouping.
- Keep active, selected, loading, invalid, and disabled states visible and accessible.

## Don't

- Don't hardcode colors, shadows, radii, or spacing when a HeroUI token or Tailwind utility exists.
- Don't use raw neutral palette classes such as `gray-*` where a semantic surface or content token applies.
- Don't use color alone to communicate state or hierarchy.
- Don't mix unrelated radius, padding, or elevation systems in one view.
- Don't make static content look interactive with hover or pressed effects.
- Don't overuse cards, borders, badges, icons, accent color, or nested heavy surfaces.
- Don't bypass HeroUI interaction behavior with inaccessible custom markup.

## Source of Truth

- Default theme variables: https://github.com/heroui-inc/heroui/blob/v3/packages/styles/themes/default/variables.css
- Tailwind token mappings: https://github.com/heroui-inc/heroui/blob/v3/packages/styles/themes/shared/theme.css
- Component documentation: https://heroui.com/docs/react/components
- Colors: https://heroui.com/docs/react/getting-started/colors
- Theming: https://heroui.com/docs/react/getting-started/theming
- Design principles: https://heroui.com/docs/react/getting-started/design-principles

When this file and the current package disagree, follow the installed HeroUI version and its theme CSS.
