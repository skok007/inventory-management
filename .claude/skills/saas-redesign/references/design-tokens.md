# Design tokens

Define these once as CSS custom properties and reference them everywhere. The point of tokens is that a spacing or color decision is made in one place; scattered raw values are what make an app feel inconsistent.

If the repo already has a palette (check `CLAUDE.md` and global styles), map its colors onto the color tokens below instead of inventing new ones. The defaults here are a slate/gray neutral scale with a blue accent.

## Contents
- Spacing
- Radius and shadow
- Typography
- Color
- Ready-to-paste block
- Mapping an existing palette
- Usage rules

## Spacing (4px base)

| Token | Value | Typical use |
|---|---|---|
| `--space-1` | 4px | icon-to-label gaps, tight badge padding |
| `--space-2` | 8px | gaps inside controls, small stack gaps |
| `--space-3` | 12px | input/button vertical padding, nav item padding |
| `--space-4` | 16px | card inner gaps, default gap between related items |
| `--space-5` | 20px | table cell horizontal padding |
| `--space-6` | 24px | card padding, gap between cards |
| `--space-8` | 32px | page padding, gap between sections |
| `--space-10` | 40px | large section separation |
| `--space-12` | 48px | page top/bottom breathing room |

## Radius and shadow

| Token | Value |
|---|---|
| `--radius-sm` | 6px (inputs, buttons, badges) |
| `--radius-md` | 10px (cards, panels) |
| `--radius-lg` | 14px (modals) |
| `--shadow-sm` | `0 1px 2px rgba(15, 23, 42, 0.06)` |
| `--shadow-md` | `0 4px 12px rgba(15, 23, 42, 0.08)` |
| `--shadow-lg` | `0 12px 32px rgba(15, 23, 42, 0.16)` (modals, drawer) |

## Typography

System font stack unless the repo sets one. Keep the scale small.

| Token | Value | Use |
|---|---|---|
| `--text-xs` | 12px / 16px | badges, table meta |
| `--text-sm` | 14px / 20px | body, nav, tables, inputs |
| `--text-base` | 16px / 24px | emphasized body |
| `--text-lg` | 18px / 28px | card titles |
| `--text-xl` | 20px / 28px | section titles |
| `--text-2xl` | 24px / 32px | page title |
| `--text-3xl` | 30px / 36px | key metric numbers |

Weights: 400 body, 500 labels and nav, 600 headings and metrics.

## Color

| Token | Default | Use |
|---|---|---|
| `--color-bg` | `#f8fafc` | app background |
| `--color-surface` | `#ffffff` | cards, tables, header |
| `--color-border` | `#e2e8f0` | all 1px borders, dividers |
| `--color-text` | `#0f172a` | primary text |
| `--color-text-muted` | `#64748b` | secondary text, labels |
| `--color-sidebar-bg` | `#0f172a` | sidebar (or `--color-surface` for a light sidebar) |
| `--color-sidebar-text` | `#cbd5e1` | sidebar links |
| `--color-sidebar-muted` | `#94a3b8` | sidebar secondary text (brand subtitle); `--color-text-muted` is too dark on a dark sidebar |
| `--color-sidebar-active-bg` | `rgba(148, 163, 184, 0.16)` | active/hover link |
| `--color-accent` | `#3b82f6` | primary buttons, focus ring, active accent |
| `--color-success` / `-soft` | `#16a34a` / `#dcfce7` | status |
| `--color-info` / `-soft` | `#2563eb` / `#dbeafe` | status |
| `--color-warning` / `-soft` | `#ca8a04` / `#fef9c3` | status |
| `--color-danger` / `-soft` | `#dc2626` / `#fee2e2` | status |

Check text/background pairs for at least 4.5:1 contrast, especially muted text and badges.

## Ready-to-paste block

```css
:root {
  --space-1: 4px;  --space-2: 8px;  --space-3: 12px; --space-4: 16px;
  --space-5: 20px; --space-6: 24px; --space-8: 32px; --space-10: 40px; --space-12: 48px;

  --radius-sm: 6px; --radius-md: 10px; --radius-lg: 14px;
  --shadow-sm: 0 1px 2px rgba(15, 23, 42, 0.06);
  --shadow-md: 0 4px 12px rgba(15, 23, 42, 0.08);
  --shadow-lg: 0 12px 32px rgba(15, 23, 42, 0.16);

  --text-xs: 0.75rem; --text-sm: 0.875rem; --text-base: 1rem;
  --text-lg: 1.125rem; --text-xl: 1.25rem; --text-2xl: 1.5rem; --text-3xl: 1.875rem;

  --color-bg: #f8fafc; --color-surface: #ffffff; --color-border: #e2e8f0;
  --color-text: #0f172a; --color-text-muted: #64748b;
  --color-sidebar-bg: #0f172a; --color-sidebar-text: #cbd5e1; --color-sidebar-muted: #94a3b8;
  --color-sidebar-active-bg: rgba(148, 163, 184, 0.16);
  --color-accent: #3b82f6;
  --color-success: #16a34a; --color-success-soft: #dcfce7;
  --color-info: #2563eb;    --color-info-soft: #dbeafe;
  --color-warning: #ca8a04; --color-warning-soft: #fef9c3;
  --color-danger: #dc2626;  --color-danger-soft: #fee2e2;

  --sidebar-width: 240px;
  --header-height: 64px;
}
```

## Mapping an existing palette
Before pasting the defaults, list the colors the app already uses for text, borders, surfaces and status, and put those values into the tokens. Worked rules:
- Where the app's status colors differ from the defaults above (for example an orange warning instead of yellow), keep the app's.
- Badge text is usually darker than the solid status color. Give it its own tokens (for example `--color-success-text`) instead of reusing `--color-success`, or contrast fails.
- Keep the app's accent if it has one; swap `--color-accent` rather than introducing a second blue.

## Usage rules
- Every margin, padding and gap is a `--space-*` token. If a design needs a value between two steps, pick the nearer step.
- Cards: `background: var(--color-surface); border: 1px solid var(--color-border); border-radius: var(--radius-md); box-shadow: var(--shadow-sm); padding: var(--space-6);`
- Focus ring on all interactive elements: `outline: 2px solid var(--color-accent); outline-offset: 2px;`
- Replace values file by file as you touch components; do not mass-rewrite files you are not otherwise changing.
