# Design system — The Privilege Office

Derived from the supplied brand mark: a beveled hexagonal monogram in brushed metal, a keyhole silhouette cut
into the counter-space and a single champagne-gold accent bar, above wide-tracked wordmark type on obsidian.

**The logo is used unmodified** (`static/img/privilege-logo-original.png`, `privilege-mark.png`). Nothing here
recolours, distorts, crops or replaces it.

## Identity

| Token | Value | Use |
| --- | --- | --- |
| `--ink` | `#0b0c0b` | Page background (obsidian) |
| `--ink-2` | `#101110` | Alternating panels, footer |
| `--panel` | `#141614` | Cards, sheets, form surfaces |
| `--panel-2` | `#191b18` | Media wells |
| `--line` | `rgba(255,255,255,.10)` | Hairline rules and borders |
| `--line-strong` | `rgba(255,255,255,.18)` | Focused borders, dividers |
| `--silver` | `#c6c4bc` | Brushed metallic silver (logo body) |
| `--silver-dim` | `#8f8d86` | Secondary labels |
| `--gold` | `#c9a96c` | Champagne accent (logo bar) |
| `--gold-2` | `#e2c48d` | Hover and emphasis |
| `--bronze` | `#7a603a` | Rules, index numerals |
| `--ivory` | `#f4f1ea` | Body copy |
| `--cream` | `#d9d3c7` | Lead copy, strong text |
| `--muted` | `#a8a49b` | Secondary copy |
| `--dim` | `#7c7972` | Metadata, fine print |

Contrast: ivory on obsidian is ~16:1; `--muted` on `--ink` is ~7.6:1; `--gold` on `--ink` is ~8.2:1. All body
and metadata pairings clear WCAG AA, most clear AAA. No neon, no glow, no gradient flourish beyond low-alpha
scrims.

## Typography

* Display: **Cormorant Garamond** (serif), used for h1–h3 and editorial numerals, with italic for the second
  clause of a headline (`A world of access. <em>One private office.</em>`). Fallbacks: Playfair Display,
  Georgia, Times.
* Interface: **Inter** (sans), used for navigation, labels, metadata and forms at 300–500 weight.
* Eyebrows: uppercase, `letter-spacing: .34em`, 0.68rem, gold — echoing the wordmark's tracking.
* Scale: `clamp()`-based. h1 2.9–5.1rem, h2 2.0–3.4rem, h3 1.15–1.5rem, body 16px/1.72, fine print 0.78rem.
* Nothing is set in all-caps body copy; uppercase is reserved for labels, eyebrows and navigation.

## Geometry and elevation

* Bevel: `clip-path: polygon(14px 0, 100% 0, 100% calc(100% - 14px), calc(100% - 14px) 100%, 0 100%, 0 14px)`
  applied to cards, panels and sheets — a direct echo of the hexagon's cut corners.
* Corner ticks and hairline frames on hero-adjacent surfaces reference the logo's beveled outline.
* Elevation is expressed with a single deep shadow (`0 24px 60px -30px rgba(0,0,0,.9)`), never with colour glows.
* Radii: none. The brand's geometry is angular, so soft corners would fight it.

## Components

* **Buttons** — `.btn` with `btn-gold` (solid champagne, obsidian text), `btn-outline` (engraved 1px silver),
  `btn-ghost` (text only). All share 52px minimum height, tracked uppercase labels and a 2px lift on hover.
* **Cards** — one component, four context variants (`.card--tables`, `--stays`, `--vehicles`, `--yachts`,
  `--jets`, `--activity`) that change the media aspect ratio and the fact set shown. Cards never display
  ratings, availability counts or fabricated scores.
* **Chips** — destination selectors, active filter summary, preference display.
* **Spec tables** — definition lists with hairline separators; used for vehicle, vessel, aircraft and property
  specifications.
* **Imagery flag** — a dashed "Illustrative imagery" marker shown on any entry whose picture is a designed
  plate rather than supplier photography or source imagery.
* **Status pills** — colour-coded but restrained (new/in review/quoted/confirmed/closed) for the staff desk only.

## Motion

One language, three intensities:

1. **Entrance** — hero copy rises 14px over 600ms with a stagger on the stat row.
2. **Scroll reveal** — sections move 22px and fade via an IntersectionObserver, with a 4-second safety timer so
   content is never left hidden, plus `beforeprint` reveal.
3. **Micro-interaction** — card lift (4px), image scale (1.06) over 800ms, hairline underline sweeps, button lift.

Parallax is limited to a single hero layer at 0.16 intensity, driven by `requestAnimationFrame`. All animation
is disabled under `prefers-reduced-motion: reduce`, and nothing delays a task completion or hijacks scrolling.

## Responsive strategy

Breakpoints: 1440 (header compaction), 1280 (grid density), 1080 (drawer navigation, single-column splits),
760 (mobile typography and one-column grids), 430 (compact brand lockup). Verified at 320, 375, 390, 430, 768,
1024, 1440 and 1920 with zero horizontal overflow. Mobile is not a compressed desktop: the drawer carries
destination and collection shortcuts, the detail page gains a fixed request bar, and grids collapse to a single
considered column rather than squeezing.

## Accessibility rules baked into the system

* Visible `:focus-visible` outline in champagne at 2px with 3px offset.
* Skip link to `#main`.
* Minimum 44×44px touch targets on all interactive chrome.
* Form controls are always wrapped in a `<label>` with a visible label; placeholders never substitute for labels.
* Headings descend strictly (`h1` → `h2` → `h3`) per page; decorative glyphs are `aria-hidden`.
* Dialogs use `role="dialog"`, `aria-modal`, focus return and Escape handling; the mobile drawer traps Tab.
* `[hidden] { display: none !important }` so author `display` rules can never expose a hidden panel.

## Global navigation (2026-11-10)

`Home · Destinations · Experiences · Stays · Transport · Concierge · About · Contact`. Destinations, Experiences,
Stays, Transport and Concierge open mega panels (live markets + coming soon; collection cards + direct routes).
Dining & nightlife, Visas & passports, Business services and Membership remain as pages and are reached from the
Experiences and Concierge panels, the footer and the mobile menu. The header CTA is "Make a request". The mobile
menu lists the same eight items, the live markets and "Coming soon".

Preview pages use `.preview-hero` (typographic by default; `--image` variant only with a licensed image),
`.preview-badge` (dot + "Coming soon" — never colour alone), `.anticipated` list and `.interest-set` checkboxes.
Office sections share `.office-tabs`.

## Destination and status components (added 2026-11-10)

| Component | Class | Use |
| --- | --- | --- |
| Place tile | `.place`, `.place__name`, `.place__meta` | Child destinations in a grid (`.place-grid`); `--static` variant for zones without a page |
| District group | `.district-list > .district` | Sri Lankan districts with their city chips |
| Service card | `.service` + `.status-chip--{state}` | One per taxonomy group on every destination page; state comes from computed coverage |
| Status track | `.status-track` with `.is-done` / `.is-current` | Five-stage request progress on `/request-status` |
| Channel card | `.channel` | Contact routes, partner categories |
| Process step | `.process__step`, `.process__roles` | `/how-it-works` |

Status chips never use colour alone: each carries its label ("3 reference entries", "By request", "Restricted").
Empty states are explicit and actionable ("Request an experience") rather than blank grids.
