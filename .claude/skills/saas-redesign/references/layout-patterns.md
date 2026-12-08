# Layout patterns: sidebar shell

A template for replacing a top nav with a left sidebar in a Vue 3 app shell. Adapt names, routes and i18n keys to the app; keep the structure. All values come from the tokens in `design-tokens.md`.

## Contents
- Structure
- Markup
- CSS
- Drawer behavior (small screens)
- Accessibility checklist
- Migration notes

## Structure

```
.app-shell (grid: sidebar | main)
├── aside.sidebar
│   ├── .sidebar-brand        company name + subtitle
│   ├── nav.sidebar-nav       one router-link per route
│   └── .sidebar-footer       language switcher, profile menu
└── .main-column
    ├── header.page-header    sticky; page title + global filters
    └── main.page-content     router-view, padded, max-width
```

Move whatever was between the old header and the content (for example a global filter bar) into `.page-header` or the top of `.page-content`. Modals stay at the shell root, outside the grid.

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
      <header class="page-header"><!-- page title, filters --></header>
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
  display: flex; flex-direction: column;
  padding: var(--space-6) var(--space-4);
  background: var(--color-sidebar-bg);
  color: var(--color-sidebar-text);
}
.sidebar-brand { padding: 0 var(--space-3) var(--space-6); }
.sidebar-brand h1 { font-size: var(--text-lg); font-weight: 600; color: #fff; }
.sidebar-brand .subtitle { font-size: var(--text-xs); color: var(--color-text-muted); }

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
.nav-icon { width: 20px; height: 20px; fill: none; stroke: currentColor; stroke-width: 1.5; }

.sidebar-footer {
  display: flex; flex-direction: column; gap: var(--space-3);
  padding-top: var(--space-4);
  border-top: 1px solid rgba(148, 163, 184, 0.2);
}

.main-column { min-width: 0; display: flex; flex-direction: column; }
.page-header {
  position: sticky; top: 0; z-index: 10;
  min-height: var(--header-height);
  display: flex; align-items: center; gap: var(--space-4);
  padding: var(--space-3) var(--space-8);
  background: var(--color-surface);
  border-bottom: 1px solid var(--color-border);
}
.page-content { padding: var(--space-8); max-width: 1440px; width: 100%; margin: 0 auto; }

.menu-toggle, .scrim { display: none; }
```

`min-width: 0` on `.main-column` matters: without it wide tables and SVG charts force horizontal page scroll in a grid layout.

If the sidebar footer controls were styled for a light header (dropdown menus, language switcher), restyle or wrap them so text stays readable on the sidebar background, and make sure their dropdowns open upward or sideways rather than being clipped by the sidebar's `overflow`.

## Drawer behavior (small screens)

```css
@media (max-width: 900px) {
  .app-shell { grid-template-columns: 1fr; }
  .sidebar {
    position: fixed; inset: 0 auto 0 0; z-index: 30;
    width: var(--sidebar-width);
    transform: translateX(-100%);
    transition: transform 0.2s ease;
    box-shadow: var(--shadow-lg);
  }
  .sidebar.open { transform: translateX(0); }
  .menu-toggle { display: inline-flex; position: fixed; top: var(--space-3); left: var(--space-3); z-index: 20; }
  .scrim { display: block; position: fixed; inset: 0; z-index: 25; background: rgba(15, 23, 42, 0.4); }
  .page-header { padding-left: calc(var(--space-8) + var(--space-6)); }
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

## Migration notes
- Delete the old `.top-nav`, `.nav-container` and `.nav-tabs` CSS once nothing references it; leaving dead styles hides regressions later.
- Pages that assumed full-width or their own outer padding may now double-pad; remove the page-level outer padding and let `.page-content` own it.
- Sticky elements inside pages (table headers, filter bars) need their `top` offset adjusted to sit under `.page-header`.
- Any `100vh` height assumptions in views should account for the sticky header.
