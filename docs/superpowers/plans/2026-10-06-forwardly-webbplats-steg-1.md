# Forwardly website v2, step 1: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the pilot landing page with the approved "Ink & highlighter" identity, a Services mega menu, a real-time 3D paper-and-stamp hero, and a `/free-check` page.

**Architecture:**
- The landing page is a Server Component that renders three sections.
- The hero is a client component. It owns:
  - a 520 vh scroll track
  - a sticky stage
  - an HTML overlay (headline, step caption, rail, annotation tags)
- The three.js scene is a React Three Fiber `<Canvas>`, loaded with `next/dynamic` and `ssr: false`.
- One `SceneDirector` reads the scroll progress each frame. It smooths it, moves the camera and writes the overlay DOM.
- Sheets, seal and stamp read the same progress in their own `useFrame`.
- All timing lives in pure functions in `scene-timeline.ts`, which are unit tested.

**Tech Stack:**
- Next.js 16.3 (App Router, Turbopack), React 19.2, Tailwind CSS 4
- three, @react-three/fiber 9
- Vitest, for the timeline only
- Playwright MCP, for visual checks

**Spec:** `docs/superpowers/specs/2026-10-06-forwardly-webbplats-design.md`

**Conventions for every task:**
- **Where to run commands:** web commands run from `~/contract-tracker/web`. Git commands run from `~/contract-tracker`.
- **After every code change:**
  - `pnpm exec tsc --noEmit` must print nothing.
  - `pnpm lint` must print nothing after `$ eslint`.
- **Before editing:** `web/AGENTS.md` says this Next.js version may differ from training data. When unsure about a Next API, read `web/node_modules/next/dist/docs/` first.
- **Language:** all site copy is in English. Code identifiers are descriptive with no abbreviations. No comments unless the *why* is non-obvious.
- **Commits:**
  - The message explains *why*.
  - End every message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  - Stage files by name, never `git add -A`.
- **Dev server:** `pnpm dev --port 3000`, started in the background. Check whether it is already running first, with `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/`.

---

## File structure

| File | Responsibility |
|---|---|
| `web/vitest.config.ts` | Vitest config (node environment, `src/**/*.test.ts`) |
| `web/src/components/hero/scene-timeline.ts` | Pure functions from scroll progress `p` (0–1) to animation state. All timing constants. |
| `web/src/components/hero/scene-timeline.test.ts` | Unit tests for the timeline |
| `web/src/components/hero/sheets.ts` | Sheet geometry constants, scene colours, the three sheet definitions |
| `web/src/components/hero/steps.ts` | The four step captions |
| `web/src/components/hero/textures.ts` | Canvas textures for documents and the seal |
| `web/src/components/hero/hero-environment.ts` | Hero mode (animated, static or text), viewport orientation, scene font loading, header height |
| `web/src/components/hero/use-scroll-progress.ts` | Scroll progress of the hero track as a mutable ref |
| `web/src/components/hero/scene-director.tsx` | Per-frame smoothing, camera and overlay DOM updates |
| `web/src/components/hero/paper-sheet.tsx` | One paper document with highlight and tag anchor |
| `web/src/components/hero/seal.tsx` | The "CHECKED" seal decal |
| `web/src/components/hero/stamp.tsx` | The stamp |
| `web/src/components/hero/paper-scene.tsx` | `<Canvas>`, lighting, ground, assembly (default export for `next/dynamic`) |
| `web/src/components/hero/hero-section.tsx` | Client component: track, stage, overlay, fallbacks |
| `web/src/components/services.ts` | Services and primary navigation data |
| `web/src/components/site-logo.tsx` | Seal logo |
| `web/src/components/site-navigation.tsx` | Client navigation: Services mega menu and mobile panel |
| `web/src/components/site-header.tsx` | Sticky header (rewritten) |
| `web/src/components/site-footer.tsx` | Footer (updated) |
| `web/src/components/pilot-request-form.tsx` | Pilot form (restyled, third checkbox) |
| `web/src/app/free-check/page.tsx` | Pilot request page |
| `web/src/app/page.tsx` | Landing page (rewritten) |
| `web/src/app/layout.tsx` | Fonts and metadata (updated) |
| `web/src/app/globals.css` | Ink & highlighter tokens (rewritten) |

---

### Task 1: Test runner and the scene timeline

**Files:**
- Create: `web/vitest.config.ts`
- Create: `web/src/components/hero/scene-timeline.ts`
- Test: `web/src/components/hero/scene-timeline.test.ts`
- Modify: `web/package.json` (add `test` script, via pnpm)

- [ ] **Step 1: Install Vitest and add the script**

Run from `web/`:
```bash
pnpm add -D vitest
npm pkg set scripts.test="vitest run"
```
Expected: `vitest` is listed under `devDependencies`, and `"test": "vitest run"` is in `scripts`.

- [ ] **Step 2: Create the Vitest config**

`web/vitest.config.ts`:
```ts
import { defineConfig } from "vitest/config";

export default defineConfig({
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
});
```

- [ ] **Step 3: Write the failing tests**

`web/src/components/hero/scene-timeline.test.ts`:
```ts
import { describe, expect, it } from "vitest";
import {
  activeStep,
  cameraSettle,
  captionOpacity,
  clamp01,
  easeInOutCubic,
  heroOpacity,
  highlightProgress,
  sealOpacity,
  stackingProgress,
  stampState,
  tagOpacity,
} from "./scene-timeline";

describe("clamp01 and easing", () => {
  it("clamps to the unit interval", () => {
    expect(clamp01(-0.5)).toBe(0);
    expect(clamp01(0.4)).toBe(0.4);
    expect(clamp01(1.7)).toBe(1);
  });

  it("eases in and out symmetrically", () => {
    expect(easeInOutCubic(0)).toBe(0);
    expect(easeInOutCubic(0.5)).toBeCloseTo(0.5);
    expect(easeInOutCubic(1)).toBe(1);
    expect(easeInOutCubic(0.25)).toBeLessThan(0.25);
  });
});

describe("hero copy and caption", () => {
  it("fades the hero copy out in the first seventh of the scroll", () => {
    expect(heroOpacity(0)).toBe(1);
    expect(heroOpacity(0.1)).toBeCloseTo(0.3);
    expect(heroOpacity(0.2)).toBe(0);
  });

  it("fades the caption in between 0.1 and 0.16", () => {
    expect(captionOpacity(0.1)).toBe(0);
    expect(captionOpacity(0.13)).toBeCloseTo(0.5);
    expect(captionOpacity(0.16)).toBeCloseTo(1);
  });

  it("switches step at 0.3, 0.5 and 0.7", () => {
    expect(activeStep(0)).toBe(0);
    expect(activeStep(0.299)).toBe(0);
    expect(activeStep(0.3)).toBe(1);
    expect(activeStep(0.5)).toBe(2);
    expect(activeStep(0.7)).toBe(3);
    expect(activeStep(1)).toBe(3);
  });

  it("settles the camera over the first 0.3", () => {
    expect(cameraSettle(0)).toBe(0);
    expect(cameraSettle(0.3)).toBe(1);
  });
});

describe("highlights and tags", () => {
  it("sweeps each highlight over 0.12, staggered by 0.045 per sheet", () => {
    expect(highlightProgress(0.3, 0)).toBe(0);
    expect(highlightProgress(0.42, 0)).toBeCloseTo(1);
    expect(highlightProgress(0.42, 1)).toBeLessThan(1);
    expect(highlightProgress(0.465, 1)).toBeCloseTo(1);
  });

  it("shows tags from 0.5 (staggered) and hides them from 0.68", () => {
    expect(tagOpacity(0.5, 0)).toBe(0);
    expect(tagOpacity(0.6, 0)).toBeCloseTo(1);
    expect(tagOpacity(0.55, 2)).toBe(0);
    expect(tagOpacity(0.7, 0)).toBeCloseTo(0.5);
    expect(tagOpacity(0.72, 0)).toBeCloseTo(0);
  });
});

describe("stacking, stamp and seal", () => {
  it("stacks the sheets between 0.7 and 0.84", () => {
    expect(stackingProgress(0.7)).toBe(0);
    expect(stackingProgress(0.84)).toBeCloseTo(1);
  });

  it("shows, lowers and lifts the stamp", () => {
    expect(stampState(0.7).visible).toBe(false);
    expect(stampState(0.75)).toEqual({ visible: true, descend: 0, lift: 0 });
    expect(stampState(0.88).descend).toBeCloseTo(1);
    expect(stampState(0.925).lift).toBe(0);
    expect(stampState(1).lift).toBeCloseTo(1);
  });

  it("presses the seal between 0.885 and 0.905", () => {
    expect(sealOpacity(0.88)).toBe(0);
    expect(sealOpacity(0.905)).toBeCloseTo(1);
  });
});
```

- [ ] **Step 4: Run the tests to verify they fail**

Run: `pnpm test`
Expected: FAIL, with "Failed to resolve import ./scene-timeline" (or "does not provide an export").

- [ ] **Step 5: Write the implementation**

`web/src/components/hero/scene-timeline.ts`:
```ts
type Window = { start: number; length: number };

const HERO_FADE_RATE = 7;
const CAMERA_SETTLE: Window = { start: 0, length: 0.3 };
const CAPTION_IN: Window = { start: 0.1, length: 0.06 };
const HIGHLIGHT = { start: 0.3, stagger: 0.045, length: 0.12 };
const TAGS_IN = { start: 0.5, stagger: 0.03, length: 0.05 };
const TAGS_OUT: Window = { start: 0.68, length: 0.04 };
const STACKING: Window = { start: 0.7, length: 0.14 };
const STAMP_VISIBLE_FROM = 0.74;
const STAMP_DESCEND: Window = { start: 0.78, length: 0.1 };
const SEAL_PRESS: Window = { start: 0.885, length: 0.02 };
const STAMP_LIFT: Window = { start: 0.925, length: 0.075 };
const STEP_BOUNDARIES = [0.3, 0.5, 0.7];

export const SMOOTHING = 0.075;

export function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value));
}

export function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function windowProgress(progress: number, { start, length }: Window): number {
  return clamp01((progress - start) / length);
}

export function heroOpacity(progress: number): number {
  return 1 - clamp01(progress * HERO_FADE_RATE);
}

export function captionOpacity(progress: number): number {
  return windowProgress(progress, CAPTION_IN);
}

export function activeStep(progress: number): number {
  return STEP_BOUNDARIES.filter((boundary) => progress >= boundary).length;
}

export function cameraSettle(progress: number): number {
  return easeInOutCubic(windowProgress(progress, CAMERA_SETTLE));
}

export function highlightProgress(progress: number, sheetIndex: number): number {
  const start = HIGHLIGHT.start + sheetIndex * HIGHLIGHT.stagger;
  return easeInOutCubic(windowProgress(progress, { start, length: HIGHLIGHT.length }));
}

export function tagOpacity(progress: number, sheetIndex: number): number {
  const start = TAGS_IN.start + sheetIndex * TAGS_IN.stagger;
  return windowProgress(progress, { start, length: TAGS_IN.length }) * (1 - windowProgress(progress, TAGS_OUT));
}

export function stackingProgress(progress: number): number {
  return easeInOutCubic(windowProgress(progress, STACKING));
}

export function stampState(progress: number): { visible: boolean; descend: number; lift: number } {
  return {
    visible: progress > STAMP_VISIBLE_FROM,
    descend: easeInOutCubic(windowProgress(progress, STAMP_DESCEND)),
    lift: easeInOutCubic(windowProgress(progress, STAMP_LIFT)),
  };
}

export function sealOpacity(progress: number): number {
  return windowProgress(progress, SEAL_PRESS);
}
```

- [ ] **Step 6: Run the tests to verify they pass**

Run: `pnpm test`
Expected: PASS, with 11 tests passed.
Then run `pnpm exec tsc --noEmit` and `pnpm lint`. Both must be clean.

- [ ] **Step 7: Commit**

```bash
git add web/package.json web/pnpm-lock.yaml web/vitest.config.ts web/src/components/hero/scene-timeline.ts web/src/components/hero/scene-timeline.test.ts
git commit -m "$(cat <<'EOF'
Put every hero animation window in one tested timeline module

The scroll sequence has eleven overlapping windows; keeping them as pure
functions with tests lets the 3D components stay dumb and lets us retune
timing without guessing.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: Scene data (sheets and steps)

**Files:**
- Create: `web/src/components/hero/sheets.ts`
- Create: `web/src/components/hero/steps.ts`

- [ ] **Step 1: Create the sheet definitions**

`web/src/components/hero/sheets.ts`:
```ts
export type Pose = { x: number; y: number; z: number; rotationY: number };

export type SheetDefinition = {
  title: string;
  subtitle: string;
  invoice: boolean;
  fan: Pose;
  stack: Pose;
  phase: number;
  highlightLine: number;
  tag: { reference: string; text: string; side: "left" | "right" };
};

export const SHEET_WIDTH = 2.4;
export const SHEET_DEPTH = 3.39;
export const SHEET_THICKNESS = 0.022;

export const SCENE_COLORS = {
  paper: "#f3f0e8",
  ink: "#17191e",
  seal: "#1f2a5c",
  highlight: "#f2c94c",
  sheet: "#fbfaf6",
  sheetSide: "#f4f2ec",
  wood: "#3b2d23",
} as const;

export const SHEETS: readonly SheetDefinition[] = [
  {
    title: "Invoice 4471",
    subtitle: "Northwind Facilities · March 2026",
    invoice: true,
    fan: { x: -2.85, y: 0.25, z: 0.35, rotationY: 0.12 },
    stack: { x: 0.06, y: 0, z: 0.05, rotationY: 0.05 },
    phase: 0.4,
    highlightLine: 8,
    tag: { reference: "§6", text: "Price +6.1 % · contract caps it at 3 %", side: "right" },
  },
  {
    title: "Customer Agreement",
    subtitle: "Linden Retail · signed 2024",
    invoice: false,
    fan: { x: 2.85, y: 0.25, z: 0.35, rotationY: -0.12 },
    stack: { x: -0.05, y: 0.03, z: -0.03, rotationY: -0.04 },
    phase: 2.1,
    highlightLine: 10,
    tag: { reference: "§5", text: "CPI increase allowed · not yet invoiced", side: "left" },
  },
  {
    title: "Service Agreement",
    subtitle: "Northwind Facilities · signed Dec 2025",
    invoice: false,
    fan: { x: 0, y: 0.55, z: -0.35, rotationY: 0 },
    stack: { x: 0, y: 0.06, z: 0, rotationY: 0 },
    phase: 4.3,
    highlightLine: 5,
    tag: { reference: "§4.2", text: "Give notice by 29 Sep 2028", side: "right" },
  },
];
```

- [ ] **Step 2: Create the step captions**

`web/src/components/hero/steps.ts`:
```ts
export const HERO_STEPS = [
  { title: "Forward a document.", text: "Email a contract or an invoice as it is. No login, no new tool." },
  { title: "We read every clause.", text: "Dates, prices and index clauses, each tied to the sentence it came from." },
  { title: "Software checks every figure.", text: "Plain code recomputes each date and amount against the document." },
  { title: "You get a checked answer.", text: "Deadlines in your calendar. Overcharges with the exact amount." },
] as const;
```

- [ ] **Step 3: Type-check and lint**

Run: `pnpm exec tsc --noEmit && pnpm lint`
Expected: no output other than `$ eslint`.

- [ ] **Step 4: Commit**

```bash
git add web/src/components/hero/sheets.ts web/src/components/hero/steps.ts
git commit -m "$(cat <<'EOF'
Describe the hero's example documents and steps as plain data

The scene, the overlay and the reduced-motion fallback all render the same
sheets and captions, so they read from one source.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: Ink & highlighter tokens, fonts and logo

**Files:**
- Modify: `web/src/app/globals.css` (full rewrite)
- Modify: `web/src/app/layout.tsx` (full rewrite)
- Create: `web/src/components/site-logo.tsx`
- Modify: `web/src/components/site-footer.tsx` (full rewrite)

- [ ] **Step 1: Rewrite the design tokens**

`web/src/app/globals.css`:
```css
@import "tailwindcss";

@theme {
  --color-paper: #f3f0e8;
  --color-card: #fffdf8;
  --color-ink: #17191e;
  --color-ink-soft: #5f625f;
  --color-ink-faint: #8d8f8b;
  --color-line: #e2ddd2;
  --color-seal: #1f2a5c;
  --color-highlight: #f2c94c;
}

@theme inline {
  --font-sans: var(--font-geist), system-ui, sans-serif;
  --font-serif: var(--font-newsreader), Georgia, serif;
  --font-mono: var(--font-geist-mono), ui-monospace, monospace;
}

@utility page-container {
  margin-inline: auto;
  max-width: 1180px;
  padding-inline: 1.5rem;
}

@layer base {
  body {
    background: var(--color-paper);
    color: var(--color-ink);
  }

  h1,
  h2,
  h3 {
    font-family: var(--font-serif);
    font-weight: 300;
    letter-spacing: -0.03em;
  }
}
```

- [ ] **Step 2: Load Newsreader, Geist and Geist Mono**

`web/src/app/layout.tsx`:
```tsx
import type { Metadata } from "next";
import { Geist, Geist_Mono, Newsreader } from "next/font/google";
import { SiteFooter } from "@/components/site-footer";
import { SiteHeader } from "@/components/site-header";
import "./globals.css";

const geist = Geist({
  variable: "--font-geist",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

const newsreader = Newsreader({
  variable: "--font-newsreader",
  subsets: ["latin"],
  style: ["normal", "italic"],
  axes: ["opsz"],
});

export const metadata: Metadata = {
  title: "Forwardly — Your contracts, checked.",
  description:
    "Forward a contract or an invoice. We find your notice deadlines and check what you are charged against what you agreed. Free during the pilot.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className={`${geist.variable} ${geistMono.variable} ${newsreader.variable} antialiased`}>
      <body className="flex min-h-screen flex-col font-sans leading-relaxed">
        <SiteHeader />
        <main className="flex-1">{children}</main>
        <SiteFooter />
      </body>
    </html>
  );
}
```

- [ ] **Step 3: Create the seal logo**

`web/src/components/site-logo.tsx`:
```tsx
import Link from "next/link";

export function SiteLogo() {
  return (
    <Link href="/" className="flex items-center gap-2.5 font-serif text-[23px] tracking-tight">
      <span aria-hidden="true" className="grid size-5 place-items-center rounded-full border-2 border-seal">
        <span className="size-2 rounded-full bg-seal" />
      </span>
      Forwardly
    </Link>
  );
}
```

- [ ] **Step 4: Update the footer**

`web/src/components/site-footer.tsx`:
```tsx
import Link from "next/link";

const footerLinks = [
  { label: "Security", href: "/security" },
  { label: "Privacy", href: "/privacy" },
  { label: "About", href: "/about" },
];

export function SiteFooter() {
  return (
    <footer className="border-t border-line py-8 text-[13.5px] text-ink-faint">
      <div className="page-container flex flex-wrap items-center justify-between gap-4">
        <span>
          © 2026 Forwardly <span className="opacity-70">(working name)</span>
        </span>
        <nav aria-label="Footer" className="flex gap-6">
          {footerLinks.map((link) => (
            <Link key={link.href} href={link.href} className="hover:text-ink">
              {link.label}
            </Link>
          ))}
        </nav>
      </div>
    </footer>
  );
}
```

- [ ] **Step 5: Type-check and lint**

Run: `pnpm exec tsc --noEmit && pnpm lint`
Expected: clean.
The old `page.tsx` and `site-header.tsx` still use `forest` and `ochre` classes. Tailwind silently ignores unknown classes, so the build stays green until Tasks 4 and 9 replace those files.

- [ ] **Step 6: Commit**

```bash
git add web/src/app/globals.css web/src/app/layout.tsx web/src/components/site-logo.tsx web/src/components/site-footer.tsx
git commit -m "$(cat <<'EOF'
Switch the site to the Ink & highlighter identity

Deep green read too close to Legora, which sits in an adjacent market.
Paper, ink, a seal mark and serif headlines come from our own story of
marking and checking documents.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: Header with the Services mega menu

**Files:**
- Create: `web/src/components/services.ts`
- Create: `web/src/components/site-navigation.tsx`
- Modify: `web/src/components/site-header.tsx` (full rewrite)

- [ ] **Step 1: Create the navigation data**

`web/src/components/services.ts`:
```ts
export type ServiceLink = {
  title: string;
  description: string;
  href: string | null;
  status: "available" | "coming-soon" | "later";
};

export const SERVICES: readonly ServiceLink[] = [
  { title: "Contract deadlines", description: "Notice dates in your calendar", href: "/services/contract-deadlines", status: "available" },
  { title: "Invoice check", description: "Charged more than agreed?", href: "/services/invoice-check", status: "available" },
  { title: "Revenue check", description: "Charging less than you could?", href: "/services/revenue-check", status: "coming-soon" },
  { title: "For consultancies", description: "Coming later", href: null, status: "later" },
];

export const PRIMARY_LINKS = [
  { label: "Security", href: "/security" },
  { label: "About", href: "/about" },
] as const;
```

- [ ] **Step 2: Create the client navigation**

`web/src/components/site-navigation.tsx`:
```tsx
"use client";

import Link from "next/link";
import { useId, useRef, useState, type FocusEvent, type KeyboardEvent } from "react";
import { PRIMARY_LINKS, SERVICES, type ServiceLink } from "@/components/services";

export function SiteNavigation() {
  const [servicesOpen, setServicesOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const servicesButtonRef = useRef<HTMLButtonElement>(null);
  const servicesMenuId = useId();
  const mobileMenuId = useId();

  function handleServicesKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Escape") {
      setServicesOpen(false);
      servicesButtonRef.current?.focus();
    }
  }

  function handleServicesBlur(event: FocusEvent<HTMLDivElement>) {
    if (!event.currentTarget.contains(event.relatedTarget)) {
      setServicesOpen(false);
    }
  }

  return (
    <>
      <nav aria-label="Main" className="hidden items-center gap-8 text-[14.5px] text-ink-soft md:flex">
        <div
          className="relative"
          onMouseEnter={() => setServicesOpen(true)}
          onMouseLeave={() => setServicesOpen(false)}
          onKeyDown={handleServicesKeyDown}
          onBlur={handleServicesBlur}
        >
          <button
            ref={servicesButtonRef}
            type="button"
            aria-expanded={servicesOpen}
            aria-controls={servicesMenuId}
            onClick={() => setServicesOpen((open) => !open)}
            className="flex items-center gap-1 hover:text-ink"
          >
            Services
            <span aria-hidden="true" className={`text-xs transition-transform ${servicesOpen ? "rotate-180" : ""}`}>
              ▾
            </span>
          </button>
          <div id={servicesMenuId} hidden={!servicesOpen} className="absolute left-1/2 top-full w-[460px] -translate-x-1/2 pt-4">
            <ul className="grid grid-cols-2 gap-1 rounded-2xl border border-line bg-card p-2 shadow-[0_24px_50px_-28px_rgba(23,25,30,0.35)]">
              {SERVICES.map((service) => (
                <li key={service.title}>
                  <ServiceItem service={service} onNavigate={() => setServicesOpen(false)} />
                </li>
              ))}
            </ul>
          </div>
        </div>
        {PRIMARY_LINKS.map((link) => (
          <Link key={link.href} href={link.href} className="hover:text-ink">
            {link.label}
          </Link>
        ))}
      </nav>

      <div className="flex items-center gap-3">
        <Link href="/free-check" className="rounded-lg bg-ink px-4 py-2.5 text-[14px] font-medium text-paper hover:bg-ink/85">
          Free check
        </Link>
        <button
          type="button"
          aria-expanded={mobileOpen}
          aria-controls={mobileMenuId}
          onClick={() => setMobileOpen((open) => !open)}
          className="rounded-lg border border-line px-3 py-2.5 text-[14px] md:hidden"
        >
          {mobileOpen ? "Close" : "Menu"}
        </button>
      </div>

      <div id={mobileMenuId} hidden={!mobileOpen} className="absolute inset-x-0 top-full border-b border-line bg-paper px-6 pb-6 md:hidden">
        <p className="pb-2 pt-4 font-mono text-[11px] uppercase tracking-[0.12em] text-ink-faint">Services</p>
        <ul className="grid gap-1">
          {SERVICES.map((service) => (
            <li key={service.title}>
              <ServiceItem service={service} onNavigate={() => setMobileOpen(false)} />
            </li>
          ))}
        </ul>
        <ul className="mt-4 grid gap-1 border-t border-line pt-4">
          {PRIMARY_LINKS.map((link) => (
            <li key={link.href}>
              <Link href={link.href} onClick={() => setMobileOpen(false)} className="block py-2 text-[15px]">
                {link.label}
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}

function ServiceItem({ service, onNavigate }: { service: ServiceLink; onNavigate: () => void }) {
  const content = (
    <>
      <span className="flex items-center gap-2 font-medium text-ink">
        {service.title}
        {service.status === "coming-soon" && (
          <span className="rounded-full bg-highlight/40 px-2 py-0.5 text-[10.5px] font-medium">Coming soon</span>
        )}
      </span>
      <span className="block text-[13px] text-ink-soft">{service.description}</span>
    </>
  );

  if (service.href === null) {
    return <div className="rounded-xl px-3 py-2.5 opacity-60">{content}</div>;
  }

  return (
    <Link href={service.href} onClick={onNavigate} className="block rounded-xl px-3 py-2.5 hover:bg-paper">
      {content}
    </Link>
  );
}
```

- [ ] **Step 3: Rewrite the header**

`web/src/components/site-header.tsx`:
```tsx
import { SiteLogo } from "@/components/site-logo";
import { SiteNavigation } from "@/components/site-navigation";

export function SiteHeader() {
  return (
    <header className="sticky top-0 z-30 h-[72px] border-b border-line/60 bg-paper/95">
      <div className="page-container relative flex h-full items-center justify-between">
        <SiteLogo />
        <SiteNavigation />
      </div>
    </header>
  );
}
```

`h-[72px]` must equal `HEADER_HEIGHT` in `hero-environment.ts` (Task 7), which sets the hero's sticky offset.

- [ ] **Step 4: Type-check and lint**

Run: `pnpm exec tsc --noEmit && pnpm lint`
Expected: clean.

- [ ] **Step 5: Verify in the browser**

Start or reuse the dev server. With the Playwright MCP at 1280 × 900, go to `http://localhost:3000/` and check four things:
1. **Hover:** hover "Services". The panel shows four items in two columns. "Revenue check" has a "Coming soon" pill, and "For consultancies" is dimmed and not a link.
2. **Escape:** run `document.querySelector('nav[aria-label=Main] button').focus()`, press Enter, then press Escape. The panel closes and focus returns to the button (`document.activeElement.textContent` starts with "Services").
3. **Mobile:** resize to 390 × 844. "Menu" opens the mobile panel with all services and links, and the label changes to "Close".
4. **No sideways scroll:** `document.documentElement.scrollWidth === 390`.

- [ ] **Step 6: Commit**

```bash
git add web/src/components/services.ts web/src/components/site-navigation.tsx web/src/components/site-header.tsx
git commit -m "$(cat <<'EOF'
Move tool details into a Services mega menu

The landing page should stay calm; the menu is where visitors who want
detail find each tool, including what is coming soon and later.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 5: The `/free-check` page

**Files:**
- Modify: `web/src/components/pilot-request-form.tsx` (full rewrite)
- Create: `web/src/app/free-check/page.tsx`

- [ ] **Step 1: Restyle the form and add the Revenue check interest box**

`web/src/components/pilot-request-form.tsx`:
```tsx
const inputClass =
  "w-full rounded-lg border border-line bg-card px-3.5 py-3 text-[15px] text-ink focus:border-transparent focus:outline-2 focus:-outline-offset-1 focus:outline-ink";

const checkOptions = [
  { value: "contract-deadlines", label: "Contract deadlines", defaultChecked: true },
  { value: "invoice-check", label: "Invoice against contract", defaultChecked: true },
  { value: "revenue-check", label: "Revenue check (coming soon): I’m interested", defaultChecked: false },
];

export function PilotRequestForm() {
  return (
    <form className="grid gap-4 text-left">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="grid gap-1.5 text-sm font-medium">
          Work email
          <input type="email" name="email" required autoComplete="email" placeholder="you@company.com" className={inputClass} />
        </label>
        <label className="grid gap-1.5 text-sm font-medium">
          Company
          <input type="text" name="company" required autoComplete="organization" placeholder="Company name" className={inputClass} />
        </label>
      </div>

      <fieldset className="grid gap-2">
        <legend className="mb-1.5 text-sm font-medium">What should we check?</legend>
        {checkOptions.map((option) => (
          <label key={option.value} className="flex items-center gap-2.5 text-[15px] text-ink-soft">
            <input type="checkbox" name="checks" value={option.value} defaultChecked={option.defaultChecked} className="size-4 accent-seal" />
            {option.label}
          </label>
        ))}
      </fieldset>

      <button type="submit" className="mt-1 cursor-pointer rounded-lg bg-ink px-[18px] py-3 text-[15px] font-medium text-paper hover:bg-ink/85">
        Request a free check
      </button>
      <p className="text-[13px] text-ink-faint">
        No documents go through this form. We reply by email with the address to forward them to.
      </p>
    </form>
  );
}
```

- [ ] **Step 2: Create the page**

`web/src/app/free-check/page.tsx`:
```tsx
import type { Metadata } from "next";
import { PilotRequestForm } from "@/components/pilot-request-form";

export const metadata: Metadata = {
  title: "Free check — Forwardly",
  description: "Request a free check of a contract and an invoice. A personal reply within two working days.",
};

const pilotTerms = [
  "A personal reply within two working days",
  "No login, no card, no commitment",
  "English and Swedish documents",
];

export default function FreeCheckPage() {
  return (
    <section className="page-container grid gap-12 py-20 md:grid-cols-[0.9fr_1.1fr] md:py-28">
      <div>
        <p className="font-mono text-[12px] uppercase tracking-[0.12em] text-ink-soft">Free pilot</p>
        <h1 className="mt-4 text-[clamp(40px,5vw,64px)] leading-[1.02]">
          Start with <em className="text-seal">one contract.</em>
        </h1>
        <p className="mt-5 max-w-[30em] text-lg text-ink-soft">
          We are testing Forwardly with a small number of companies. You get a checked answer for free. We learn from
          real documents.
        </p>
        <ul className="mt-8 grid gap-3 text-[15.5px] text-ink-soft">
          {pilotTerms.map((term) => (
            <li key={term} className="border-l-2 border-highlight pl-3">
              {term}
            </li>
          ))}
        </ul>
      </div>
      <div className="rounded-2xl border border-line bg-card p-7">
        <PilotRequestForm />
      </div>
    </section>
  );
}
```

- [ ] **Step 3: Type-check, lint and look**

Run: `pnpm exec tsc --noEmit && pnpm lint`. It must be clean.
Then open `http://localhost:3000/free-check` at 1280 × 900 and 390 × 844, and check:
- two columns on desktop and one column on mobile
- three checkboxes, with the Revenue check box unticked
- no horizontal scroll

- [ ] **Step 4: Commit**

```bash
git add web/src/components/pilot-request-form.tsx web/src/app/free-check/page.tsx
git commit -m "$(cat <<'EOF'
Give the pilot request its own page and measure Revenue check interest

The landing page no longer carries a form; the header and hero buttons
lead here. An opt-in box for the unbuilt Revenue check tells us whether
it is worth building before we build it.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 6: 3D dependencies and canvas textures

**Files:**
- Modify: `web/package.json` (via pnpm)
- Create: `web/src/components/hero/hero-environment.ts` (only the `SceneFonts` type for now; completed in Task 7)
- Create: `web/src/components/hero/textures.ts`

- [ ] **Step 1: Install three and React Three Fiber**

Run from `web/`:
```bash
pnpm add three @react-three/fiber
pnpm add -D @types/three
```
Expected: `@react-three/fiber` 9.x is installed. Its peer range covers React 19.2.

- [ ] **Step 2: Create the font type (stub of the environment module)**

`web/src/components/hero/hero-environment.ts`:
```ts
export type SceneFonts = { serif: string; sans: string };
```

- [ ] **Step 3: Create the textures**

`web/src/components/hero/textures.ts`:
```ts
import * as THREE from "three";
import type { SceneFonts } from "./hero-environment";
import { SCENE_COLORS, type SheetDefinition } from "./sheets";

export const TEXTURE_WIDTH = 1024;
export const TEXTURE_HEIGHT = 1448;
export const TEXTURE_MARGIN = 96;

const LINE_WIDTHS = [0.92, 0.88, 0.95, 0.7, 0.9, 0.84, 0.93, 0.6, 0.9, 0.87, 0.94, 0.72, 0.89, 0.91, 0.66, 0.9, 0.85, 0.5];
const FIRST_LINE_Y = 330;
const LINE_SPACING = 58;
const TEXT_WIDTH = TEXTURE_WIDTH - TEXTURE_MARGIN * 2;

export type SheetTexture = {
  texture: THREE.CanvasTexture;
  highlightLineCenter: number;
  highlightLineWidth: number;
};

function createCanvas(width: number, height: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  if (!context) {
    throw new Error("Canvas 2D context is not available");
  }
  return [canvas, context];
}

function toTexture(canvas: HTMLCanvasElement): THREE.CanvasTexture {
  const texture = new THREE.CanvasTexture(canvas);
  texture.anisotropy = 8;
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

export function createDocumentTexture(definition: SheetDefinition, fonts: SceneFonts): SheetTexture {
  const [canvas, context] = createCanvas(TEXTURE_WIDTH, TEXTURE_HEIGHT);
  context.fillStyle = SCENE_COLORS.sheet;
  context.fillRect(0, 0, TEXTURE_WIDTH, TEXTURE_HEIGHT);

  context.fillStyle = SCENE_COLORS.ink;
  context.font = `500 64px ${fonts.serif}`;
  context.fillText(definition.title, TEXTURE_MARGIN, 170);
  context.fillStyle = "#8b8d8a";
  context.font = `400 30px ${fonts.sans}`;
  context.fillText(definition.subtitle, TEXTURE_MARGIN, 222);
  context.fillStyle = "#e2ded4";
  context.fillRect(TEXTURE_MARGIN, 262, TEXT_WIDTH, 3);

  context.fillStyle = "#cfcbc3";
  LINE_WIDTHS.forEach((ratio, line) => {
    const y = FIRST_LINE_Y + line * LINE_SPACING;
    const width = TEXT_WIDTH * ratio;
    if (definition.invoice && line > 4 && line < 12) {
      context.fillRect(TEXTURE_MARGIN, y - 7, width * 0.55, 14);
      context.fillRect(TEXTURE_WIDTH - TEXTURE_MARGIN - 150, y - 7, 150, 14);
      return;
    }
    context.beginPath();
    context.roundRect(TEXTURE_MARGIN, y - 7, width, 14, 7);
    context.fill();
  });

  return {
    texture: toTexture(canvas),
    highlightLineCenter: FIRST_LINE_Y + definition.highlightLine * LINE_SPACING,
    highlightLineWidth: TEXT_WIDTH * LINE_WIDTHS[definition.highlightLine],
  };
}

export function createSealTexture(color: string, sansFont: string): THREE.CanvasTexture {
  const [canvas, context] = createCanvas(512, 512);
  context.strokeStyle = color;
  context.fillStyle = color;
  context.lineWidth = 16;
  context.beginPath();
  context.arc(256, 256, 228, 0, Math.PI * 2);
  context.stroke();
  context.lineWidth = 5;
  context.beginPath();
  context.arc(256, 256, 196, 0, Math.PI * 2);
  context.stroke();
  context.textAlign = "center";
  context.font = `600 74px ${sansFont}`;
  context.fillText("CHECKED", 256, 280);
  context.font = `500 26px ${sansFont}`;
  context.fillText("F O R W A R D L Y", 256, 190);
  context.fillText("EVERY FIGURE VERIFIED", 256, 345);

  context.globalCompositeOperation = "destination-out";
  for (let speck = 0; speck < 900; speck++) {
    context.globalAlpha = Math.random() * 0.6;
    context.beginPath();
    context.arc(Math.random() * 512, Math.random() * 512, Math.random() * 2.2, 0, Math.PI * 2);
    context.fill();
  }
  context.globalAlpha = 1;
  context.globalCompositeOperation = "source-over";
  return toTexture(canvas);
}
```

- [ ] **Step 4: Type-check and lint**

Run: `pnpm exec tsc --noEmit && pnpm lint`
Expected: clean.

- [ ] **Step 5: Commit**

```bash
git add web/package.json web/pnpm-lock.yaml web/src/components/hero/hero-environment.ts web/src/components/hero/textures.ts
git commit -m "$(cat <<'EOF'
Draw the hero's documents and seal as canvas textures

Generating them in code keeps the scene free of image assets, so copy and
colours can change without a design tool and nothing heavy is downloaded.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 7: Hero environment and scroll progress

**Files:**
- Modify: `web/src/components/hero/hero-environment.ts` (full rewrite)
- Create: `web/src/components/hero/use-scroll-progress.ts`

- [ ] **Step 1: Complete the environment module**

`web/src/components/hero/hero-environment.ts`:
```ts
export type HeroMode = "animated" | "static" | "text";
export type SceneFonts = { serif: string; sans: string };

export const HEADER_HEIGHT = 72;

const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";
let webglSupport: boolean | undefined;

function supportsWebGL(): boolean {
  if (webglSupport === undefined) {
    const canvas = document.createElement("canvas");
    webglSupport = Boolean(canvas.getContext("webgl2") ?? canvas.getContext("webgl"));
  }
  return webglSupport;
}

export function getHeroMode(): HeroMode {
  if (!supportsWebGL()) {
    return "text";
  }
  return window.matchMedia(REDUCED_MOTION_QUERY).matches ? "static" : "animated";
}

export function getServerHeroMode(): HeroMode {
  return "animated";
}

export function subscribeToHeroMode(onChange: () => void): () => void {
  const query = window.matchMedia(REDUCED_MOTION_QUERY);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

export function isPortraitViewport(): boolean {
  return window.innerWidth < window.innerHeight;
}

export function subscribeToViewport(onChange: () => void): () => void {
  window.addEventListener("resize", onChange);
  return () => window.removeEventListener("resize", onChange);
}

export async function loadSceneFonts(): Promise<SceneFonts> {
  const styles = getComputedStyle(document.documentElement);
  const serif = styles.getPropertyValue("--font-newsreader").trim();
  const sans = styles.getPropertyValue("--font-geist").trim();
  await Promise.all([
    document.fonts.load(`500 64px ${serif}`),
    document.fonts.load(`400 30px ${sans}`),
    document.fonts.load(`600 74px ${sans}`),
  ]);
  return { serif, sans };
}
```

- [ ] **Step 2: Create the scroll progress hook**

`web/src/components/hero/use-scroll-progress.ts`:
```ts
import { useEffect, useRef, type RefObject } from "react";
import { HEADER_HEIGHT } from "./hero-environment";
import { clamp01 } from "./scene-timeline";

export type ScrollProgress = { target: number; current: number };

export function useScrollProgress(trackRef: RefObject<HTMLElement | null>, enabled: boolean): RefObject<ScrollProgress> {
  const progressRef = useRef<ScrollProgress>({ target: 0, current: 0 });

  useEffect(() => {
    const progress = progressRef.current;
    if (!enabled) {
      progress.target = 1;
      progress.current = 1;
      return;
    }

    function readScroll() {
      const track = trackRef.current;
      if (!track) {
        return;
      }
      const scrollable = track.offsetHeight - (window.innerHeight - HEADER_HEIGHT);
      progress.target = scrollable > 0 ? clamp01((HEADER_HEIGHT - track.getBoundingClientRect().top) / scrollable) : 0;
    }

    readScroll();
    window.addEventListener("scroll", readScroll, { passive: true });
    window.addEventListener("resize", readScroll);
    return () => {
      window.removeEventListener("scroll", readScroll);
      window.removeEventListener("resize", readScroll);
    };
  }, [trackRef, enabled]);

  return progressRef;
}
```

- [ ] **Step 3: Type-check, lint and run tests**

Run: `pnpm exec tsc --noEmit && pnpm lint && pnpm test`
Expected: clean, and 11 tests pass.

- [ ] **Step 4: Commit**

```bash
git add web/src/components/hero/hero-environment.ts web/src/components/hero/use-scroll-progress.ts
git commit -m "$(cat <<'EOF'
Decide the hero mode and track scroll progress outside React state

Scroll progress changes every frame; keeping it in a ref avoids sixty
re-renders a second. Reduced-motion users and browsers without WebGL get
a static scene or plain text instead of the scroll sequence.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 8: The 3D scene

**Files:**
- Create: `web/src/components/hero/paper-sheet.tsx`
- Create: `web/src/components/hero/seal.tsx`
- Create: `web/src/components/hero/stamp.tsx`
- Create: `web/src/components/hero/scene-director.tsx`
- Create: `web/src/components/hero/paper-scene.tsx`

- [ ] **Step 1: Create the paper sheet**

`web/src/components/hero/paper-sheet.tsx`:
```tsx
import { useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef, type ReactNode, type RefObject } from "react";
import * as THREE from "three";
import type { SceneFonts } from "./hero-environment";
import { highlightProgress, stackingProgress } from "./scene-timeline";
import { SCENE_COLORS, SHEET_DEPTH, SHEET_THICKNESS, SHEET_WIDTH, type SheetDefinition } from "./sheets";
import { createDocumentTexture, TEXTURE_HEIGHT, TEXTURE_MARGIN, TEXTURE_WIDTH } from "./textures";
import type { ScrollProgress } from "./use-scroll-progress";

type PaperSheetProps = {
  definition: SheetDefinition;
  index: number;
  fonts: SceneFonts;
  progressRef: RefObject<ScrollProgress>;
  groupRef: RefObject<THREE.Group | null>;
  anchorRef: RefObject<THREE.Object3D | null>;
  children?: ReactNode;
};

const lerp = THREE.MathUtils.lerp;
const toLocalX = (pixels: number) => -SHEET_WIDTH / 2 + (pixels / TEXTURE_WIDTH) * SHEET_WIDTH;
const toLocalY = (pixels: number) => (0.5 - pixels / TEXTURE_HEIGHT) * SHEET_DEPTH;

export function PaperSheet({ definition, index, fonts, progressRef, groupRef, anchorRef, children }: PaperSheetProps) {
  const highlightRef = useRef<THREE.Mesh>(null);
  const sheetTexture = useMemo(() => createDocumentTexture(definition, fonts), [definition, fonts]);
  const materials = useMemo(() => {
    const side = new THREE.MeshStandardMaterial({ color: SCENE_COLORS.sheetSide, roughness: 0.95 });
    const face = new THREE.MeshStandardMaterial({ map: sheetTexture.texture, roughness: 0.92 });
    return [side, side, face, side, side, side];
  }, [sheetTexture]);
  const highlightGeometry = useMemo(() => new THREE.PlaneGeometry(1, 0.085).translate(0.5, 0, 0), []);

  useEffect(() => {
    return () => {
      sheetTexture.texture.dispose();
      new Set(materials).forEach((material) => material.dispose());
    };
  }, [sheetTexture, materials]);
  useEffect(() => () => highlightGeometry.dispose(), [highlightGeometry]);

  const startX = toLocalX(TEXTURE_MARGIN) - 0.03;
  const lineY = toLocalY(sheetTexture.highlightLineCenter);
  const fullWidth = (sheetTexture.highlightLineWidth / TEXTURE_WIDTH) * SHEET_WIDTH + 0.06;
  const anchorX = definition.tag.side === "left" ? startX : startX + fullWidth;

  useFrame(({ clock }) => {
    const group = groupRef.current;
    const highlight = highlightRef.current;
    if (!group || !highlight) {
      return;
    }
    const progress = progressRef.current.current;
    const stacking = stackingProgress(progress);
    const sway = 1 - stacking;
    const time = clock.elapsedTime;
    const { fan, stack, phase } = definition;
    group.position.set(
      lerp(fan.x, stack.x, stacking),
      lerp(fan.y, stack.y, stacking) + Math.sin(time * 0.8 + phase) * 0.06 * sway,
      lerp(fan.z, stack.z, stacking),
    );
    group.rotation.set(
      Math.sin(time * 0.6 + phase) * 0.03 * sway,
      lerp(fan.rotationY, stack.rotationY, stacking),
      Math.cos(time * 0.7 + phase) * 0.025 * sway,
    );
    highlight.scale.x = Math.max(0.0001, fullWidth * highlightProgress(progress, index));
  });

  return (
    <group ref={groupRef}>
      <mesh material={materials} castShadow receiveShadow>
        <boxGeometry args={[SHEET_WIDTH, SHEET_THICKNESS, SHEET_DEPTH]} />
      </mesh>
      <group rotation-x={-Math.PI / 2} position-y={SHEET_THICKNESS / 2 + 0.0015}>
        <mesh ref={highlightRef} geometry={highlightGeometry} position={[startX, lineY, 0.001]} scale-x={0.0001}>
          <meshBasicMaterial color={SCENE_COLORS.highlight} transparent opacity={0.75} depthWrite={false} toneMapped={false} />
        </mesh>
        <object3D ref={anchorRef} position={[anchorX, lineY, 0]} />
        {children}
      </group>
    </group>
  );
}
```

- [ ] **Step 2: Create the seal**

`web/src/components/hero/seal.tsx`:
```tsx
import { useFrame } from "@react-three/fiber";
import { useEffect, useMemo, useRef, type RefObject } from "react";
import * as THREE from "three";
import { sealOpacity } from "./scene-timeline";
import { SCENE_COLORS } from "./sheets";
import { createSealTexture } from "./textures";
import type { ScrollProgress } from "./use-scroll-progress";

type SealProps = {
  sansFont: string;
  progressRef: RefObject<ScrollProgress>;
  sealRef: RefObject<THREE.Mesh | null>;
};

export function Seal({ sansFont, progressRef, sealRef }: SealProps) {
  const materialRef = useRef<THREE.MeshBasicMaterial>(null);
  const texture = useMemo(() => createSealTexture(SCENE_COLORS.seal, sansFont), [sansFont]);
  useEffect(() => () => texture.dispose(), [texture]);

  useFrame(() => {
    const seal = sealRef.current;
    const material = materialRef.current;
    if (!seal || !material) {
      return;
    }
    const pressed = sealOpacity(progressRef.current.current);
    material.opacity = pressed * 0.92;
    seal.scale.setScalar(THREE.MathUtils.lerp(1.08, 1, pressed));
  });

  return (
    <mesh ref={sealRef} position={[0.42, -0.95, 0.002]} rotation-z={-0.22}>
      <planeGeometry args={[1.15, 1.15]} />
      <meshBasicMaterial ref={materialRef} map={texture} transparent opacity={0} depthWrite={false} toneMapped={false} />
    </mesh>
  );
}
```

- [ ] **Step 3: Create the stamp**

`web/src/components/hero/stamp.tsx`:
```tsx
import { useFrame } from "@react-three/fiber";
import { useMemo, useRef, type RefObject } from "react";
import * as THREE from "three";
import { stampState } from "./scene-timeline";
import { SCENE_COLORS, SHEET_THICKNESS } from "./sheets";
import type { ScrollProgress } from "./use-scroll-progress";

type StampProps = {
  progressRef: RefObject<ScrollProgress>;
  sealRef: RefObject<THREE.Mesh | null>;
  topSheetRef: RefObject<THREE.Group | null>;
};

export function Stamp({ progressRef, sealRef, topSheetRef }: StampProps) {
  const groupRef = useRef<THREE.Group>(null);
  const sealPosition = useMemo(() => new THREE.Vector3(), []);

  useFrame(() => {
    const group = groupRef.current;
    const seal = sealRef.current;
    const topSheet = topSheetRef.current;
    if (!group || !seal || !topSheet) {
      return;
    }
    const { visible, descend, lift } = stampState(progressRef.current.current);
    seal.getWorldPosition(sealPosition);
    const surfaceY = topSheet.position.y + SHEET_THICKNESS / 2;
    group.visible = visible;
    group.position.set(sealPosition.x + lift * 1.9, surfaceY + (1 - descend) * 6 + lift * 1.1, sealPosition.z - lift * 0.4);
    group.rotation.y = -0.22 + (1 - descend) * 0.8;
  });

  return (
    <group ref={groupRef} visible={false}>
      <mesh castShadow position-y={0.08}>
        <cylinderGeometry args={[0.6, 0.6, 0.16, 64]} />
        <meshStandardMaterial color={SCENE_COLORS.seal} roughness={0.4} metalness={0.15} />
      </mesh>
      <mesh castShadow position-y={0.46}>
        <cylinderGeometry args={[0.17, 0.24, 0.6, 40]} />
        <meshStandardMaterial color={SCENE_COLORS.wood} roughness={0.5} />
      </mesh>
      <mesh castShadow position-y={0.9}>
        <sphereGeometry args={[0.27, 40, 20]} />
        <meshStandardMaterial color={SCENE_COLORS.wood} roughness={0.5} />
      </mesh>
    </group>
  );
}
```

- [ ] **Step 4: Create the scene director**

`web/src/components/hero/scene-director.tsx`:
```tsx
import { useFrame } from "@react-three/fiber";
import { useMemo, useRef, type RefObject } from "react";
import * as THREE from "three";
import {
  SMOOTHING,
  activeStep,
  cameraSettle,
  captionOpacity,
  heroOpacity,
  stackingProgress,
  tagOpacity,
} from "./scene-timeline";
import { HERO_STEPS } from "./steps";
import type { ScrollProgress } from "./use-scroll-progress";

type OverlayElements = {
  hero: HTMLElement;
  caption: HTMLElement;
  count: HTMLElement;
  title: HTMLElement;
  text: HTMLElement;
  example: HTMLElement;
  railMarks: HTMLElement[];
  tags: HTMLElement[];
};

function collectOverlayElements(root: HTMLElement): OverlayElements | null {
  const find = (selector: string) => root.querySelector<HTMLElement>(selector);
  const hero = find("[data-hero-copy]");
  const caption = find("[data-caption]");
  const count = find("[data-caption-count]");
  const title = find("[data-caption-title]");
  const text = find("[data-caption-text]");
  const example = find("[data-example-label]");
  if (!hero || !caption || !count || !title || !text || !example) {
    return null;
  }
  return {
    hero,
    caption,
    count,
    title,
    text,
    example,
    railMarks: [...root.querySelectorAll<HTMLElement>("[data-rail-mark]")],
    tags: [...root.querySelectorAll<HTMLElement>("[data-tag]")],
  };
}

type SceneDirectorProps = {
  progressRef: RefObject<ScrollProgress>;
  overlayRef: RefObject<HTMLElement | null>;
  anchorRefs: RefObject<THREE.Object3D | null>[];
  animated: boolean;
};

const lerp = THREE.MathUtils.lerp;

export function SceneDirector({ progressRef, overlayRef, anchorRefs, animated }: SceneDirectorProps) {
  const elementsRef = useRef<OverlayElements | null>(null);
  const shownStepRef = useRef(0);
  const projected = useMemo(() => new THREE.Vector3(), []);

  useFrame(({ camera, size }) => {
    const progress = progressRef.current;
    progress.current += (progress.target - progress.current) * SMOOTHING;
    const p = progress.current;
    const stacking = stackingProgress(p);

    if (camera instanceof THREE.PerspectiveCamera) {
      const fov = size.width < size.height ? 50 : 34;
      if (camera.fov !== fov) {
        camera.fov = fov;
        camera.updateProjectionMatrix();
      }
    }
    camera.position.set(0, lerp(8.6, 7.6, stacking), lerp(7.6, 6.2, stacking));
    camera.lookAt(0, lerp(-1.2, -0.25, cameraSettle(p)), lerp(0.3, 0, stacking));
    camera.updateMatrixWorld();

    if (!animated) {
      return;
    }
    if (!elementsRef.current && overlayRef.current) {
      elementsRef.current = collectOverlayElements(overlayRef.current);
    }
    const elements = elementsRef.current;
    if (!elements) {
      return;
    }

    elements.hero.style.opacity = String(heroOpacity(p));
    elements.hero.style.transform = `translateY(${-p * 140}px)`;
    elements.caption.style.opacity = String(captionOpacity(p));

    const step = activeStep(p);
    if (step !== shownStepRef.current) {
      shownStepRef.current = step;
      elements.count.textContent = `0${step + 1} / 0${HERO_STEPS.length}`;
      elements.title.textContent = HERO_STEPS[step].title;
      elements.text.textContent = HERO_STEPS[step].text;
      elements.railMarks.forEach((mark, index) => {
        mark.dataset.active = String(index === step);
      });
    }

    let strongestTag = 0;
    elements.tags.forEach((tag, index) => {
      const opacity = tagOpacity(p, index);
      strongestTag = Math.max(strongestTag, opacity);
      tag.style.opacity = String(opacity);
      const anchor = anchorRefs[index]?.current;
      if (opacity === 0 || !anchor) {
        return;
      }
      anchor.getWorldPosition(projected).project(camera);
      const x = (projected.x * 0.5 + 0.5) * size.width;
      const y = (-projected.y * 0.5 + 0.5) * size.height;
      const shift = tag.dataset.side === "left" ? "calc(-100% - 10px)" : "10px";
      tag.style.transform = `translate(${x}px, ${y}px) translate(${shift}, -50%)`;
    });
    elements.example.style.opacity = String(strongestTag);
  });

  return null;
}
```

- [ ] **Step 5: Create the canvas and assembly**

`web/src/components/hero/paper-scene.tsx`:
```tsx
"use client";

import { Canvas, useThree } from "@react-three/fiber";
import { createRef, useEffect, useMemo, useRef, type RefObject } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";
import type { SceneFonts } from "./hero-environment";
import { PaperSheet } from "./paper-sheet";
import { SceneDirector } from "./scene-director";
import { Seal } from "./seal";
import { SCENE_COLORS, SHEETS } from "./sheets";
import { Stamp } from "./stamp";
import type { ScrollProgress } from "./use-scroll-progress";

type PaperSceneProps = {
  progressRef: RefObject<ScrollProgress>;
  overlayRef: RefObject<HTMLElement | null>;
  fonts: SceneFonts;
  animated: boolean;
  portrait: boolean;
  active: boolean;
};

function Lighting() {
  const { gl, scene } = useThree();

  useEffect(() => {
    const generator = new THREE.PMREMGenerator(gl);
    const environment = generator.fromScene(new RoomEnvironment(), 0.04).texture;
    scene.environment = environment;
    scene.environmentIntensity = 0.7;
    return () => {
      scene.environment = null;
      environment.dispose();
      generator.dispose();
    };
  }, [gl, scene]);

  return (
    <>
      <directionalLight
        position={[3, 10, 4]}
        color="#fffaf0"
        intensity={1.6}
        castShadow
        shadow-mapSize={[2048, 2048]}
        shadow-camera-left={-8}
        shadow-camera-right={8}
        shadow-camera-top={8}
        shadow-camera-bottom={-8}
        shadow-radius={14}
        shadow-blurSamples={20}
        shadow-bias={-0.0004}
      />
      <mesh rotation-x={-Math.PI / 2} position-y={-1.1} receiveShadow>
        <planeGeometry args={[60, 60]} />
        <shadowMaterial opacity={0.11} />
      </mesh>
    </>
  );
}

export default function PaperScene({ progressRef, overlayRef, fonts, animated, portrait, active }: PaperSceneProps) {
  const sheetRefs = useMemo(() => SHEETS.map(() => createRef<THREE.Group>()), []);
  const anchorRefs = useMemo(() => SHEETS.map(() => createRef<THREE.Object3D>()), []);
  const sealRef = useRef<THREE.Mesh>(null);
  const topIndex = SHEETS.length - 1;
  const frameloop = !active ? "never" : animated ? "always" : "demand";

  return (
    <Canvas
      shadows={portrait ? "percentage" : "variance"}
      dpr={portrait ? [1, 1.5] : [1, 2]}
      camera={{ fov: 34, near: 0.1, far: 100, position: [0, 8.6, 7.6] }}
      frameloop={frameloop}
      onCreated={({ gl }) => {
        gl.toneMapping = THREE.NeutralToneMapping;
      }}
    >
      <color attach="background" args={[SCENE_COLORS.paper]} />
      <SceneDirector progressRef={progressRef} overlayRef={overlayRef} anchorRefs={anchorRefs} animated={animated} />
      <Lighting />
      {SHEETS.map((sheet, index) => (
        <PaperSheet
          key={sheet.title}
          definition={sheet}
          index={index}
          fonts={fonts}
          progressRef={progressRef}
          groupRef={sheetRefs[index]}
          anchorRef={anchorRefs[index]}
        >
          {index === topIndex && <Seal sansFont={fonts.sans} progressRef={progressRef} sealRef={sealRef} />}
        </PaperSheet>
      ))}
      <Stamp progressRef={progressRef} sealRef={sealRef} topSheetRef={sheetRefs[topIndex]} />
    </Canvas>
  );
}
```

`SceneDirector` must be the first child inside `<Canvas>`. `useFrame` callbacks run in mount order, so the progress is smoothed before the sheets, seal and stamp read it.

- [ ] **Step 6: Type-check and lint**

Run: `pnpm exec tsc --noEmit && pnpm lint`
Expected: clean.

If the React Compiler lint rules flag the ref mutations inside `useFrame` callbacks (for example `react-hooks/immutability`), do not silence them globally. Read the rule's message first:
- **The flagged value comes from a ref or a three.js object:** that is the intended pattern for R3F. Disable the rule on that single line with an `eslint-disable-next-line` comment that names the rule.
- **Anything else:** fix the code.

- [ ] **Step 7: Commit**

```bash
git add web/src/components/hero/paper-sheet.tsx web/src/components/hero/seal.tsx web/src/components/hero/stamp.tsx web/src/components/hero/scene-director.tsx web/src/components/hero/paper-scene.tsx
git commit -m "$(cat <<'EOF'
Build the paper, highlighter and stamp scene in React Three Fiber

The motif comes from our own product story (marking clauses and stamping
them checked) rather than Legora's glass layers. One director smooths the
scroll and drives the overlay so every part reads the same progress.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 9: Hero section and the new landing page

**Files:**
- Create: `web/src/components/hero/hero-section.tsx`
- Modify: `web/src/app/page.tsx` (full rewrite)

- [ ] **Step 1: Create the hero section**

`web/src/components/hero/hero-section.tsx`:
```tsx
"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import {
  getHeroMode,
  getServerHeroMode,
  isPortraitViewport,
  loadSceneFonts,
  subscribeToHeroMode,
  subscribeToViewport,
  type SceneFonts,
} from "./hero-environment";
import { SHEETS } from "./sheets";
import { HERO_STEPS } from "./steps";
import { useScrollProgress } from "./use-scroll-progress";

const PaperScene = dynamic(() => import("./paper-scene"), { ssr: false });

export function HeroSection() {
  const mode = useSyncExternalStore(subscribeToHeroMode, getHeroMode, getServerHeroMode);
  const portrait = useSyncExternalStore(subscribeToViewport, isPortraitViewport, () => false);
  const [fonts, setFonts] = useState<SceneFonts | null>(null);
  const [onScreen, setOnScreen] = useState(true);
  const trackRef = useRef<HTMLElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const animated = mode === "animated";
  const progressRef = useScrollProgress(trackRef, animated);

  useEffect(() => {
    let cancelled = false;
    loadSceneFonts().then((loaded) => {
      if (!cancelled) {
        setFonts(loaded);
      }
    });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const stage = stageRef.current;
    if (!stage) {
      return;
    }
    const observer = new IntersectionObserver(([entry]) => setOnScreen(entry.isIntersecting));
    observer.observe(stage);
    return () => observer.disconnect();
  }, []);

  return (
    <section ref={trackRef} aria-labelledby="hero-title" className={animated ? "relative h-[520vh]" : "relative"}>
      <div
        ref={stageRef}
        className={animated ? "sticky top-[72px] h-[calc(100svh-72px)] overflow-hidden" : "relative h-[78svh] overflow-hidden"}
      >
        {mode !== "text" && fonts && (
          <div aria-hidden="true" className="absolute inset-0">
            <PaperScene
              progressRef={progressRef}
              overlayRef={stageRef}
              fonts={fonts}
              animated={animated}
              portrait={portrait}
              active={onScreen}
            />
          </div>
        )}
        <div data-hero-copy className="pointer-events-none absolute inset-x-0 bottom-[8vh] z-10 px-6 text-center">
          <h1 id="hero-title" className="text-[clamp(44px,6.4vw,88px)] leading-[0.98]">
            Your contracts, <em className="text-seal">checked.</em>
          </h1>
          <p className="mt-4 text-[17px] text-ink-soft">Forward the paperwork. We tell you what it means for your money.</p>
          <Link
            href="/free-check"
            className="pointer-events-auto mt-6 inline-block rounded-lg bg-ink px-5 py-3 text-[14.5px] font-medium text-paper hover:bg-ink/85"
          >
            Request a free check
          </Link>
        </div>
        {animated && <SceneOverlay />}
      </div>
      <ol className={animated ? "sr-only" : "page-container grid gap-6 py-16 md:grid-cols-4"}>
        {HERO_STEPS.map((step, index) => (
          <li key={step.title}>
            <p className="font-mono text-[12px] tracking-[0.12em] text-ink-soft">
              0{index + 1} / 0{HERO_STEPS.length}
            </p>
            <p className="mt-2 font-serif text-2xl font-light">{step.title}</p>
            <p className="mt-1 text-[15px] text-ink-soft">{step.text}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

function SceneOverlay() {
  return (
    <>
      <div data-caption className="pointer-events-none absolute inset-x-0 bottom-[6vh] z-10 px-6 text-center opacity-0">
        <p data-example-label className="mb-3 font-mono text-[11px] tracking-[0.12em] text-ink-soft opacity-0">
          EXAMPLE DOCUMENTS
        </p>
        <p data-caption-count className="font-mono text-[12px] tracking-[0.12em] text-ink-soft">
          01 / 0{HERO_STEPS.length}
        </p>
        <p data-caption-title className="mt-2 font-serif text-[clamp(26px,3vw,40px)] font-light tracking-[-0.02em]">
          {HERO_STEPS[0].title}
        </p>
        <p data-caption-text className="mt-1.5 text-[15px] text-ink-soft">
          {HERO_STEPS[0].text}
        </p>
      </div>
      <div className="absolute right-8 top-1/2 z-10 hidden -translate-y-1/2 flex-col gap-2.5 md:flex">
        {HERO_STEPS.map((step, index) => (
          <i
            key={step.title}
            data-rail-mark
            data-active={index === 0}
            className="block h-[26px] w-0.5 rounded-sm bg-ink/15 transition-all duration-300 data-[active=true]:h-[42px] data-[active=true]:bg-ink"
          />
        ))}
      </div>
      {SHEETS.map((sheet) => (
        <div
          key={sheet.title}
          data-tag
          data-side={sheet.tag.side}
          className="pointer-events-none absolute left-0 top-0 z-10 whitespace-nowrap rounded border border-ink/10 bg-card px-2.5 py-1.5 text-[12.5px] opacity-0 shadow-[0_10px_24px_-14px_rgba(0,0,0,0.35)] data-[side=left]:border-r-[3px] data-[side=left]:border-r-seal data-[side=right]:border-l-[3px] data-[side=right]:border-l-seal"
        >
          <b className="mr-1.5 font-mono text-[11.5px] font-medium text-seal">{sheet.tag.reference}</b>
          {sheet.tag.text}
        </div>
      ))}
    </>
  );
}
```

- [ ] **Step 2: Rewrite the landing page**

`web/src/app/page.tsx`:
```tsx
import Link from "next/link";
import { HeroSection } from "@/components/hero/hero-section";

export default function HomePage() {
  return (
    <>
      <HeroSection />

      <section className="page-container py-32 text-center md:py-44">
        <h2 className="mx-auto max-w-[16em] text-[clamp(36px,5vw,68px)] leading-[1.02]">
          AI proposes. Software verifies. <em className="text-seal">A person approves.</em>
        </h2>
        <p className="mx-auto mt-6 max-w-[34em] text-lg text-ink-soft">
          Every figure comes with the sentence it came from. When a document is unclear, we say so instead of guessing.
        </p>
        <Link
          href="/security"
          className="mt-8 inline-block text-[15px] font-medium underline decoration-highlight decoration-[3px] underline-offset-[6px] hover:decoration-seal"
        >
          How we handle your documents →
        </Link>
      </section>

      <section className="border-t border-line">
        <div className="page-container py-28 text-center md:py-36">
          <h2 className="text-[clamp(34px,4.4vw,58px)] leading-[1.04]">Start with one contract.</h2>
          <p className="mt-5 text-lg text-ink-soft">Free during the pilot. A personal reply within two working days.</p>
          <Link
            href="/free-check"
            className="mt-9 inline-block rounded-lg bg-ink px-6 py-3.5 text-[15px] font-medium text-paper hover:bg-ink/85"
          >
            Request a free check
          </Link>
        </div>
      </section>
    </>
  );
}
```

- [ ] **Step 3: Confirm no old tokens remain**

Run from `web/`: `grep -rnE "forest|ochre|eyebrow|paper-deep" src || echo CLEAN`
Expected: `CLEAN`.

- [ ] **Step 4: Type-check, lint and test**

Run: `pnpm exec tsc --noEmit && pnpm lint && pnpm test`
Expected: clean, and 11 tests pass.

- [ ] **Step 5: Commit**

```bash
git add web/src/components/hero/hero-section.tsx web/src/app/page.tsx
git commit -m "$(cat <<'EOF'
Make the landing page three calm sections around the 3D hero

The founder wanted the page to feel premium and uncluttered: one moving
idea, one trust statement and one invitation, with every detail moved to
Services and the free-check page.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 10: Browser verification and fixes

**Files:**
- Modify only the files the checks show are wrong.

- [ ] **Step 1: Desktop scroll positions**

Use the Playwright MCP at 1280 × 900 on `http://localhost:3000/`. For each p in 0, 0.4, 0.6 and 1, run:
```js
async () => {
  const track = document.querySelector('section[aria-labelledby="hero-title"]');
  const scrollable = track.offsetHeight - (innerHeight - 72);
  window.scrollTo(0, track.offsetTop - 72 + scrollable * P);
  await new Promise((resolve) => setTimeout(resolve, 2500));
}
```
Replace `P` with the value, then take a screenshot and check:

| p | Expected |
|---|---|
| 0 | Three sheets fanned out above the headline "Your contracts, checked.", with the button visible and nothing clipped by the header. |
| 0.4 | Yellow highlights on the sheets. The caption reads "02 / 04 · We read every clause." The hero copy is gone. |
| 0.6 | Three tags next to their highlights, none clipped at the viewport edge, with "EXAMPLE DOCUMENTS" visible. Caption 03 / 04. |
| 1 | The sheets are stacked, the seal "CHECKED" is visible and the stamp is lifted to the right. Caption 04 / 04. |

Also run `browser_console_messages` at level `error`. Expected: 0 errors, except a hydration warning that mentions `caret-color`. That one comes from Playwright's screenshot caret hiding, not from our code.

- [ ] **Step 2: Mobile**

Resize to 390 × 844 and repeat p = 0 and p = 1. Check:
- the sheets fit the width with the wider field of view
- the rail is hidden
- `document.documentElement.scrollWidth === 390`

- [ ] **Step 3: Reduced motion**

Emulate `prefers-reduced-motion: reduce` with `browser_emulate_media`, then reload. Check:
- the hero is short, with no 520 vh track: `document.querySelector('section[aria-labelledby="hero-title"]').offsetHeight < 1500`
- the scene shows the final stacked state with the seal
- the four steps are listed as visible text under the scene

Reset the emulation afterwards.

- [ ] **Step 4: Fix what failed, then re-run the affected checks**

For every failed check, fix the cause in the relevant file. Then run `pnpm exec tsc --noEmit && pnpm lint && pnpm test` and repeat only the failed checks.

- [ ] **Step 5: Commit (only if Step 4 changed files)**

```bash
git add <the files changed in Step 4, by name>
git commit -m "$(cat <<'EOF'
Fix hero issues found in the desktop, mobile and reduced-motion checks

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 11: Keep the spec honest

**Files:**
- Modify: `docs/superpowers/specs/2026-10-06-forwardly-webbplats-design.md`

- [ ] **Step 1: Record the dependency change**

In the section "Teknik", replace:
```
**Nya beroenden:** `three`, `@react-three/fiber`, `@react-three/drei` och `@types/three`. Inga andra animationsbibliotek används.
```
with:
```
**Nya beroenden:** `three`, `@react-three/fiber` och `@types/three`, plus `vitest` för tidslinjens tester. drei behövdes inte: miljöljuset kommer från three.js egen RoomEnvironment. Inga andra animationsbibliotek används.
```

- [ ] **Step 2: Commit**

```bash
git add docs/superpowers/specs/2026-10-06-forwardly-webbplats-design.md
git commit -m "$(cat <<'EOF'
Note in the website spec that drei turned out to be unnecessary

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```
