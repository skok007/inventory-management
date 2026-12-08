# Layout patterns: sidebar shell

A template for replacing a top nav with a left sidebar in a Vue 3 app shell. Adapt names, routes and i18n keys to the app; keep the structure. The shell classes (`.sidebar`, `.shell-header`, `.page-content`, `.nav-link`) are deliberately specific, but grep the app for each before using it: views often already define `.page-header`, `.card` or `.subtitle`, and a collision silently restyles every page. Rename the shell class, never the views' classes. All values come from the tokens in `design-tokens.md`.

## Contents
- Structure
- Markup
- CSS
- Drawer behavior (small screens)
- Accessibility checklist
- i18n keys to add
- Migration notes

## Structure

```
.app-shell (grid: sidebar | main)
├── aside.sidebar
│   ├── .sidebar-brand        company name + subtitle
│   ├── nav.sidebar-nav       one router-link per route
│   └── .sidebar-footer       language switcher, profile menu
└── .main-column
    ├── header.shell-header    sticky; page title + global filters
    └── main.page-content     router-view, padded, max-width
```

Move whatever was between the old header and the content (for example a global filter bar) into `.shell-header` or the top of `.page-content`. Modals stay at the shell root, outside the grid.

## Markup

```vue
<template>
  <div class="app-shell">
    <button class="menu-toggle" :aria-expanded="sidebarOpen" aria-controls="sidebar"
            @click="sidebarOpen = !sidebarOpen">
      <!-- inline SVG menu icon; aria-label from i18n -->
    </button>

    <aside id="sidebar" class="sidebar" :class="{ open: sidebarOpen }">
      <div class="sidebar-brand">
        <h1>{{ t('nav.companyName') }}</h1>
        <span class="subtitle">{{ t('nav.subtitle') }}</span>
      </div>

      <nav class="sidebar-nav" :aria-label="t('nav.primary')">
        <router-link v-for="item in navItems" :key="item.to" :to="item.to"
                     class="nav-link" @click="sidebarOpen = false">
          <svg class="nav-icon" viewBox="0 0 20 20" aria-hidden="true"><!-- icon path --></svg>
          <span>{{ item.label }}</span>
        </router-link>
      </nav>

      <div class="sidebar-footer">
        <LanguageSwitcher />
        <ProfileMenu />
      </div>
    </aside>

    <div v-if="sidebarOpen" class="scrim" @click="sidebarOpen = false"></div>

    <div class="main-column">
      <header class="shell-header"><!-- page title, filters --></header>
      <main class="page-content"><router-view /></main>
    </div>
  </div>
</template>
```

Build `navItems` as a computed array in `setup()` (each item has a unique `to`, an i18n label, and an icon) so labels follow language changes and `v-for` has a stable key. `router-link` already adds `router-link-exact-active` and `aria-current="page"` to the active link; style that class instead of duplicating route comparisons, unless the existing code compares `$route.path` for nested routes.

## CSS

```css
.app-shell {
  display: grid;
  grid-template-columns: var(--sidebar-width) 1fr;
  min-height: 100vh;
  background: var(--color-bg);
  color: var(--color-text);
}

.sidebar {
  position: sticky; top: 0; height: 100vh;
  z-index: 20; /* above .shell-header (10) so footer dropdowns that overflow the sidebar paint over it */
  display: flex; flex-direction: column;
  padding: var(--space-6) var(--space-4);
  background: var(--color-sidebar-bg);
  color: var(--color-sidebar-text);
}
.sidebar-brand { padding: 0 var(--space-3) var(--space-6); }
.sidebar-brand h1 { font-size: var(--text-lg); font-weight: 600; color: #fff; }
/* Reset legacy brand styles: an old global .subtitle often carries a border-left and padding */
.sidebar-brand .subtitle { display: block; font-size: var(--text-xs); color: var(--color-sidebar-muted); border-left: none; padding-left: 0; }

.sidebar-nav { display: flex; flex-direction: column; gap: var(--space-1); flex: 1; overflow-y: auto; }
.nav-link {
  display: flex; align-items: center; gap: var(--space-3);
  padding: var(--space-3);
  border-radius: var(--radius-sm);
  font-size: var(--text-sm); font-weight: 500;
  color: inherit; text-decoration: none;
  border-left: 2px solid transparent;
}
.nav-link:hover { background: var(--color-sidebar-active-bg); }
.nav-link.router-link-exact-active {
  background: var(--color-sidebar-active-bg);
  border-left-color: var(--color-accent);
  color: #fff;
}
.nav-icon { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }

.sidebar-footer {
  display: flex; flex-direction: column; gap: var(--space-3);
  padding-top: var(--space-4);
  border-top: 1px solid rgba(148, 163, 184, 0.2);
}

.main-column { min-width: 0; display: flex; flex-direction: column; }
.shell-header {
  position: sticky; top: 0; z-index: 10;
  min-height: var(--header-height);
  display: flex; align-items: center; gap: var(--space-4);
  padding: var(--space-3) var(--space-8);
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
}
.page-content { padding: var(--space-8); max-width: 1440px; width: 100%; margin: 0 auto; }

.menu-toggle { display: none; width: 40px; height: 40px; }
.scrim { display: none; }
```

`min-width: 0` on `.main-column` matters: without it wide tables and SVG charts force horizontal page scroll in a grid layout.

Footer controls (language switcher, profile menu) were usually built for a light header, so they need their own pass:
- Restyle the trigger buttons for the sidebar background (light text, `width: 100%`, hover from `--color-sidebar-active-bg`).
- Keep the dropdown panel a normal white surface with dark text; only the trigger is dark.
- Open dropdowns upward (`bottom: 100%; left: 0`) because the footer sits at the bottom of the viewport. A dropdown wider than the sidebar is fine as long as no ancestor clips it, so keep `overflow-y: auto` on `.sidebar-nav` only and never on `.sidebar` or the footer.
- Check the mobile drawer too: a dropdown wider than the drawer must not run off-screen.

## Drawer behavior (small screens)

```css
@media (max-width: 900px) {
  .app-shell { grid-template-columns: 1fr; }
  .sidebar {
    position: fixed; inset: 0 auto 0 0; z-index: 30;
    width: var(--sidebar-width);
    transform: translateX(-100%);
    /* visibility keeps the closed drawer's links out of the tab order; it flips after the slide-out finishes */
    visibility: hidden;
    transition: transform 0.2s ease, visibility 0s linear 0.2s;
    box-shadow: var(--shadow-lg);
  }
  .sidebar.open { transform: translateX(0); visibility: visible; transition-delay: 0s; }
  .menu-toggle { display: inline-flex; position: fixed; top: var(--space-3); left: var(--space-3); z-index: 20; }
  .scrim { display: block; position: fixed; inset: 0; z-index: 25; background: rgba(15, 23, 42, 0.4); }
  /* Clear the fixed 40px toggle; filter-heavy headers would eat the viewport if sticky, so let them scroll and wrap */
  .shell-header { position: static; flex-wrap: wrap; padding: var(--space-3) var(--space-4) var(--space-3) calc(var(--space-4) + 40px + var(--space-3)); }
  .page-content { padding: var(--space-4); }
}
```

Close the drawer on route change and on `Escape`. Respect `prefers-reduced-motion` by dropping the transition.

## Accessibility checklist
- `<nav>` has an `aria-label`; the active link exposes `aria-current="page"`.
- Menu toggle has an accessible name, `aria-expanded` and `aria-controls`.
- Every interactive element has a visible focus ring from tokens.
- Icons are decorative (`aria-hidden="true"`) because each link has a text label.
- Tab order is: skip target or toggle, nav links, sidebar footer, page content.

## i18n keys to add
The markup introduces strings that usually do not exist yet. Add each to every locale file, with the same key:
- a label for the nav's `aria-label` (for example `nav.primary`)
- a label for the menu toggle (for example `nav.openMenu`)
- any nav label that was hardcoded in the old top nav; move it to a key instead of copying the literal

## Migration notes
- Active state: remove the old manual `:class="{ active: $route.path === '/x' }"` bindings and their `.active` CSS. Use `router-link-exact-active` for the root link (`/`), because plain `router-link-active` matches `/` on every route.
- Page titles stay inside each view unless the project already centralizes them. Do not add route `meta.title` plumbing unless asked.
- Remove position offsets that assumed the old sticky top nav (for example a filter bar's `top: 70px`), and its own background and padding if it now lives in `.shell-header`.
- Delete the old `.top-nav`, `.nav-container` and `.nav-tabs` CSS once nothing references it; leaving dead styles hides regressions later.
- Pages that assumed full-width or their own outer padding may now double-pad; remove the page-level outer padding and let `.page-content` own it.
- Sticky elements inside pages (table headers, filter bars) need their `top` offset adjusted to sit under `.shell-header`.
- Any `100vh` height assumptions in views should account for the sticky header.
