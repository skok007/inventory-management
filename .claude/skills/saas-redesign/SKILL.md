---
name: saas-redesign
description: Redesign a Vue 3 application's UI into a modern SaaS-style interface with a vertical navigation sidebar on the left instead of a top nav bar, a consistent spacing scale, and a polished professional look. Use this skill whenever the user asks to modernize, restyle, rebrand, "make it look like a SaaS product", add a sidebar or left nav, replace the top navigation, introduce design tokens or consistent spacing, or generally make a Vue app look more professional, even if they never say "SaaS" or "redesign".
---

# SaaS Redesign for Vue 3 apps

Turn an existing Vue 3 app into a modern SaaS-style interface: persistent left sidebar, a page header, tokenized spacing and color, and consistent components. The goal is a restyle and re-layout. Behavior, routes, data flow and i18n stay exactly as they are, because users judge a redesign by whether the app still works the same.

## Ground rules (read first)

1. **Project rules win.** Read the repo's `CLAUDE.md` (root and `client/`) before touching anything. Its palette, component conventions, language rules (for example "no emojis in UI") and tool rules override the defaults in this skill. If it says `.vue` work goes to a specific subagent (such as `vue-expert`), delegate it there and pass along the plan from this skill.
2. **Preserve behavior.** Do not rename routes, props, emits, store/composable APIs, i18n keys or API calls. Add new i18n keys to every locale file instead of hardcoding strings.
3. **Work in small, reviewable steps.** Tokens, then shell, then shared components, then views. Verify visually after each so a regression is easy to attribute.
4. **Match each file's existing script style.** Apps mix `setup()`, `<script setup>` and Options API, and project docs may show a different skeleton. Follow what the file already uses rather than converting it.

## Workflow

### 1. Audit
- Find the app shell (usually `App.vue`), the router, the nav links, global styles, and any shared components (filter bars, modals, menus).
- List the routes and their nav labels, and where the language switcher and profile menu live.
- Grep for hardcoded colors, pixel margins/paddings and font sizes, to size the cleanup. Record the existing palette; keep it unless the user asks for a new one.
- Note what sits between the header and the content (for example a global filter bar). It moves into the content column, not the sidebar.
- Grep for the class names the new shell introduces (`.sidebar`, `.shell-header`, `.page-content`, `.nav-link`, `.card`, `.subtitle`) and for any existing `.page-header`. Views often define these already, and a collision silently restyles every page. Rename the shell's class, not the views'.
- Check whether page titles live in each view or are centralized. Keep them where they are.

### 2. Define tokens
Put design tokens as CSS custom properties in the global stylesheet (or a `tokens.css` imported once). Use the scale in `references/design-tokens.md`. The key idea is a **4px-based spacing scale** (`--space-1` to `--space-12`) used for every margin, padding and gap, plus radius, shadow, type and color tokens. Replace ad hoc values with tokens as each component is touched, and do not leave a mix of raw pixels and tokens in the same file. Do not mass-rewrite files you are not otherwise changing. Map the app's existing colors onto the color tokens first (see "Mapping an existing palette" in the reference), so the redesign changes layout and rhythm, not the brand.

### 3. Build the sidebar shell
Replace the top nav with the layout in `references/layout-patterns.md`:
- Fixed-width left sidebar (about 240px) containing, top to bottom: brand block, primary nav links, then a footer area with the language switcher and profile menu.
- Main column to the right with a sticky shell header (the global filter controls if the app has them) above the scrollable content. Page titles stay in each view unless the project already centralizes them.
- Active link state driven by the router (`router-link-active` or the existing `$route.path` comparison), with a clear but quiet highlight such as a tinted background and a left accent.
- Icons: use small inline SVGs, consistent 18-20px, 1.5px stroke, `currentColor`. Do not add an icon library unless the repo already has one. Never use emoji.
- Responsive: below about 900px the sidebar collapses to an off-canvas drawer toggled by a menu button. Keep it keyboard accessible (focus order, `aria-current="page"` on the active link, `aria-label` on the nav and toggle).

### 4. Normalize shared components and views
Work in this priority order: the shell, then global classes (cards, tables, badges, loading and error states), then shared components, then individual views only where they conflict with the new shell or tokens. Do not mass-edit every view in one pass; list the raw values you left as a follow-up. Apply the same treatment everywhere so pages feel like one product:
- **Page layout**: consistent content max-width and padding, section spacing from the scale, one page title style.
- **Cards and panels**: one surface style (background, 1px border, radius, subtle shadow) used by every card, table wrapper and chart container.
- **Tables**: sticky or clearly separated header row, row hover, right-aligned numerics, consistent cell padding.
- **Buttons, inputs, selects**: shared heights, radii and focus rings from tokens; primary, secondary and ghost variants only.
- **Status colors**: reuse the app's existing status palette via tokens (success, info, warning, danger) as soft tinted badges.
- **Modals**: shared overlay, radius, padding and header/footer rhythm.
- **Charts**: keep the existing chart implementation; only align colors, fonts and container spacing with the tokens.
- **Lists in templates**: use stable unique keys in `v-for`, never the index. Fix any you pass through.

### 5. Verify
- Pre-flight: check which ports the app needs (for example `lsof -iTCP:3000,8001`). If another checkout already holds them, the browser would show the old UI; stop and ask, or start yours on alternate ports. If dependencies, the build or the browser tools cannot run, do not claim success: say clearly that the redesign is unverified and what was blocked.
- Browser hygiene: use a single browser tab and navigate within it (drive the router from `evaluate` to hop between routes), and close the browser when finished. Do the browser checks yourself rather than delegating them to an unattended subagent; a looping agent can open dozens of tabs.
- Start the app using the repo's documented commands and open it in a browser. Use the Playwright MCP tools if the project lists them, otherwise whatever browser tooling is available.
- Measure, don't eyeball: for every route at every width, check `document.documentElement.scrollWidth > clientWidth` and list the elements whose right edge passes the viewport. This catches overflow that screenshots miss.
- The 1024px check matters most. A 240px sidebar leaves a content column of only about 784px, so fixed two-column grids (`repeat(2, 1fr)`) and wide flex chart rows that fit under a top nav now overflow the page. Fix these in the view with `repeat(auto-fit, minmax(min(100%, 360px), 1fr))` for grids and `overflow-x: auto` on chart rows, so they scroll inside their card. This is the "views that conflict" case from step 4.
- Before calling an overflow a regression, load the original app at the same width and compare. Apps that were never responsive often overflow on phones already; a redesign that reduces the overflow is an improvement, and finishing mobile layouts of every view is follow-up work, not part of this skill's scope. Record those routes in the report.
- Check every route at desktop (about 1440px), tablet (about 1024px) and mobile (about 390px) widths. Confirm: sidebar visible and active state correct, no horizontal page scroll, no overlapping or clipped content, drawer works on mobile, modals still open from the sidebar footer, filters still change data.
- Check the browser console for new errors or warnings.
- Run the frontend build and any existing tests; a redesign must not break them.
- Take before/after screenshots when the user wants proof; keep them out of the repo unless asked.

### 6. Report
Summarize what changed (shell, tokens, components, views), anything you intentionally left alone, and any follow-ups. Mention new i18n keys and any visual decisions the user may want to tune (sidebar width, accent color).

## Quality bar
A good result looks like one designed product, not a re-skin: every page shares the same header, spacing rhythm and surface style; nothing uses a spacing value outside the scale; hover, focus and active states exist on everything interactive; and the sidebar works by keyboard and on small screens.

## Reference files
- `references/design-tokens.md`: spacing, radius, shadow, type and color token tables with a ready-to-paste `:root` block. Read in step 2.
- `references/layout-patterns.md`: sidebar shell template (markup, CSS, drawer behavior, accessibility). Read in step 3.
