# Home page redesign, step 2: invoice comparison Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the section "Charged more than *you agreed?*" under the signature sequence on `/`. It has three tabs. Each tab shows a contract excerpt beside an invoice, with the compared rows level and joined by a blue wire. Each result has a clickable §-badge that opens the source chain: source → calculation → conclusion.

**Architecture:**
- **Data:** all invoice figures go into `web/src/content/examples.ts`, next to the deadline example. Numbers are stored as literals, and tests check the arithmetic. The Invoice check service page imports the same figures.
- **Layout:** the two sheets share rows through CSS subgrid, so compared rows are level without any measuring. The wire is a grid item in the gap column on the linked row, so there is no SVG and no JS geometry.
- **Behaviour:**
  - Tab keyboard handling is a pure function with tests.
  - The tabs component and the source panel are small client components with React state.
- **Tests:** there is no DOM test setup (Vitest runs in `node`), so the UI is checked with Playwright.

**Tech Stack:** Next.js 16.3 (App Router), React 19.2, Tailwind CSS 4, Vitest, Playwright MCP.

**Spec:** `docs/superpowers/specs/2026-10-07-startsida-dokumentsekvens-design.md`, sections "2. Avtal och faktura möts", "Källhänvisningar", "Arkitektur", "Test" and "Verifiering".

**Conventions for every task:**
- **Where to run commands:** web commands run from `~/contract-tracker/web`. Git commands run from `~/contract-tracker`.
- **Branch:** `home-invoice-comparison`, created from `main` in Task 1.
- **After every code change:** `pnpm exec tsc --noEmit` prints nothing, and `pnpm lint` prints nothing after `$ eslint`.
- **Next.js:** `web/AGENTS.md` warns this Next.js version may differ from training data. When unsure about a Next API, read `web/node_modules/next/dist/docs/`.
- **Copy:** all site copy is in English, exactly as written here. Do not change it without asking. The companies are made up. Amounts exclude VAT.
- **Code:** descriptive identifiers, no comments unless the *why* is non-obvious.
- **Commits:**
  - The message explains *why*.
  - End every message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  - Stage files by name, never `git add -A`, and never stage `web/AGENTS.md`.
- **Dev server:** check with `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/`. If it is not running, start `pnpm dev --port 3000` in the background.

**Deliberate choices where the spec is silent:**
- **Under 768px:** the sheets stack (contract above invoice). The wire is hidden, and both linked rows keep their yellow highlight. A sideways wire cannot join two stacked sheets without crossing text.
- **"Needs review" tab:** it has no §-badge, because its result cites no clause.
- **"Billed after the contract ended" tab:** the source chain shows the two dates instead of arithmetic.
- **Kept until step 3:** the existing trust and closing sections on `/`. The new section goes between the sequence and the trust section.

---

## File structure

| File | Status | Responsibility |
|---|---|---|
| `web/src/content/examples.ts` | modify | Adds `formatAmount`, `PRICE_CHECK`, `PERIOD_CHECK`, `INVOICE_COMPARISONS` and their types. |
| `web/src/content/examples.test.ts` | modify | Arithmetic, dates, verbatim quotes and highlights. |
| `web/src/components/tab-navigation.ts` | create | `tabIndexAfterKey`: arrow keys, Home and End for the tab list. |
| `web/src/components/tab-navigation.test.ts` | create | Wrap-around and ignored keys. |
| `web/src/components/highlighted-text.tsx` | create | Renders a text with one phrase marked yellow. |
| `web/src/components/source-reference.tsx` | create | The §-badge button and its panel: source → calculation → conclusion. |
| `web/src/components/invoice-comparison.tsx` | create | The section: heading, tabs, sheets, wire and result. |
| `web/src/app/globals.css` | modify | The `marker` utility and the `comparison-in` animation. |
| `web/src/app/page.tsx` | modify | Places `InvoiceComparison` after `SignatureSequence`. |
| `web/src/app/services/invoice-check/page.tsx` | modify | Builds its example rows from `PRICE_CHECK`. |

---

### Task 1: Invoice example data

**Files:**
- Modify: `web/src/content/examples.ts` (append at the end)
- Test: `web/src/content/examples.test.ts` (append at the end, and extend the import)

- [ ] **Step 1: Create the branch**

```bash
cd ~/contract-tracker && git checkout main && git checkout -b home-invoice-comparison
```

Expected: `Switched to a new branch 'home-invoice-comparison'`

- [ ] **Step 2: Write the failing tests**

In `web/src/content/examples.test.ts`, change the import line to:

```ts
import { DEADLINE_EXAMPLE, INVOICE_COMPARISONS, PERIOD_CHECK, PRICE_CHECK, formatAmount, keyPhrasesOf } from "./examples";
```

Append at the end of the file:

```ts
describe("the price check example", () => {
  const check = PRICE_CHECK;

  it("allows the monthly fee raised by the capped index", () => {
    expect(Math.round((check.monthlyFee * (100 + check.capPercent)) / 100)).toBe(check.allowedAfterIndexation);
    expect(Math.round((check.monthlyFee * check.capPercent) / 100)).toBe(check.allowedAdjustment);
  });

  it("charges the fee plus the uncapped increase", () => {
    expect(Math.round((check.monthlyFee * check.chargedIncreasePercent) / 100)).toBe(check.chargedAdjustment);
    expect(check.monthlyFee + check.chargedAdjustment).toBe(check.charged);
  });

  it("overcharges by the difference", () => {
    expect(check.charged - check.allowedAfterIndexation).toBe(check.overcharge);
    expect(check.chargedAdjustment - check.allowedAdjustment).toBe(check.overcharge);
  });
});

describe("the period check example", () => {
  it("bills a period that starts the day after the contract ends", () => {
    expect(addDays(PERIOD_CHECK.contractEnds, 1)).toBe(PERIOD_CHECK.invoicePeriodStart);
  });
});

describe("the invoice comparisons", () => {
  it("formats amounts with thousands separators", () => {
    expect(formatAmount(4200)).toBe("4,200");
    expect(formatAmount(130)).toBe("130");
  });

  it("has one tab per outcome", () => {
    expect(INVOICE_COMPARISONS.map((example) => example.id)).toEqual(["over-price", "after-end", "needs-review"]);
  });

  it("quotes every source word for word from its own excerpt", () => {
    for (const example of INVOICE_COMPARISONS) {
      const source = example.result.source;
      if (!source) continue;
      const excerptLines = example.rows.flatMap((row) => (row.contract ? [row.contract] : []));
      const quotedLine = excerptLines.find((line) => line.reference === source.reference);
      expect(quotedLine?.text).toBe(source.quote);
      expect(quotedLine?.heading).toBe(source.heading);
      expect(source.quote).toContain(source.phrase);
    }
  });

  it("highlights only phrases that are in the text", () => {
    for (const row of INVOICE_COMPARISONS.flatMap((example) => example.rows)) {
      if (row.contract?.highlight) {
        expect(row.contract.text).toContain(row.contract.highlight);
      }
    }
  });

  it("links or flags a row that exists, never both", () => {
    for (const example of INVOICE_COMPARISONS) {
      for (const index of [example.linkedRow, example.reviewRow]) {
        if (index !== null) {
          expect(example.rows[index]?.invoice).toBeDefined();
        }
      }
      expect(example.linkedRow === null || example.reviewRow === null).toBe(true);
    }
  });

  it("links a contract line to an invoice line on the same row", () => {
    for (const example of INVOICE_COMPARISONS) {
      if (example.linkedRow !== null) {
        expect(example.rows[example.linkedRow].contract).toBeDefined();
      }
    }
  });
});
```

`addDays` already exists at the top of the test file.

- [ ] **Step 3: Run the tests to see them fail**

Run: `cd ~/contract-tracker/web && pnpm test src/content/examples.test.ts`
Expected: FAIL. `INVOICE_COMPARISONS`, `PERIOD_CHECK`, `PRICE_CHECK` and `formatAmount` are not exported.

- [ ] **Step 4: Add the data**

Append to `web/src/content/examples.ts`:

```ts
const AMOUNT_FORMAT = new Intl.NumberFormat("en-US");

export function formatAmount(amount: number): string {
  return AMOUNT_FORMAT.format(amount);
}

export const PRICE_CHECK = {
  monthlyFee: 4200,
  capPercent: 3,
  chargedIncreasePercent: 6.1,
  chargedAdjustment: 256,
  allowedAdjustment: 126,
  allowedAfterIndexation: 4326,
  charged: 4456,
  overcharge: 130,
} as const;

export const PERIOD_CHECK = {
  contractEnds: "2026-08-31",
  invoicePeriodStart: "2026-09-01",
  charged: 2450,
} as const;

export type ComparisonContractLine = { reference: string; heading: string; text: string; highlight?: string };
export type ComparisonInvoiceLine = { description: string; amount: number; highlighted?: boolean };
export type ComparisonRow = { contract?: ComparisonContractLine; invoice?: ComparisonInvoiceLine };

export type SourceTrail = {
  reference: string;
  heading: string;
  quote: string;
  phrase: string;
  calculation: readonly string[];
  conclusion: string;
};

export type ComparisonVerdict = { label: string; amount?: number; suffix?: string; explanation?: string };

export type InvoiceComparisonExample = {
  id: "over-price" | "after-end" | "needs-review";
  tabLabel: string;
  contract: { title: string; subtitle: string };
  invoice: { title: string; subtitle: string };
  rows: readonly ComparisonRow[];
  linkedRow: number | null;
  reviewRow: number | null;
  result: {
    details: readonly { label: string; amount: number }[];
    verdict: ComparisonVerdict;
    source?: SourceTrail;
  };
};

const NORTHWIND_CONTRACT = { title: "Service Agreement", subtitle: "Northwind Facilities AB · signed Dec 2025" };
const NORTHWIND_INVOICE = { title: "Invoice 4471", subtitle: "Northwind Facilities · March 2026" };

const FEE_LINE: ComparisonContractLine = {
  reference: "§2",
  heading: "Fees",
  text: `The monthly fee is SEK ${formatAmount(PRICE_CHECK.monthlyFee)}, excluding VAT.`,
};

const PRICE_ADJUSTMENT_LINE: ComparisonContractLine = {
  reference: "§6",
  heading: "Price adjustment",
  text: `Prices may be adjusted once a year by CPI, capped at ${PRICE_CHECK.capPercent} % a year.`,
  highlight: `capped at ${PRICE_CHECK.capPercent} % a year`,
};

const CONTRACT_END_LINE: ComparisonContractLine = {
  reference: "§3",
  heading: "Term",
  text: "The agreement ends on 31 August 2026 without further notice.",
  highlight: "ends on 31 August 2026",
};

const FACILITY_SERVICES: ComparisonInvoiceLine = { description: "Facility services, March", amount: PRICE_CHECK.monthlyFee };

const overchargeConclusion = `Overcharge SEK ${formatAmount(PRICE_CHECK.overcharge)} a month`;
const outsidePeriodConclusion = `Billed outside the contract period: SEK ${formatAmount(PERIOD_CHECK.charged)}`;

export const INVOICE_COMPARISONS: readonly InvoiceComparisonExample[] = [
  {
    id: "over-price",
    tabLabel: "Over the agreed price",
    contract: NORTHWIND_CONTRACT,
    invoice: NORTHWIND_INVOICE,
    rows: [
      { contract: FEE_LINE, invoice: FACILITY_SERVICES },
      {
        contract: PRICE_ADJUSTMENT_LINE,
        invoice: {
          description: `Price adjustment +${PRICE_CHECK.chargedIncreasePercent} %`,
          amount: PRICE_CHECK.chargedAdjustment,
          highlighted: true,
        },
      },
    ],
    linkedRow: 1,
    reviewRow: null,
    result: {
      details: [
        { label: "Allowed after indexation", amount: PRICE_CHECK.allowedAfterIndexation },
        { label: "Charged", amount: PRICE_CHECK.charged },
      ],
      verdict: { label: "Overcharge", amount: PRICE_CHECK.overcharge, suffix: "a month" },
      source: {
        reference: PRICE_ADJUSTMENT_LINE.reference,
        heading: PRICE_ADJUSTMENT_LINE.heading,
        quote: PRICE_ADJUSTMENT_LINE.text,
        phrase: `capped at ${PRICE_CHECK.capPercent} % a year`,
        calculation: [
          `${formatAmount(PRICE_CHECK.monthlyFee)} × ${((100 + PRICE_CHECK.capPercent) / 100).toFixed(2)} = ${formatAmount(PRICE_CHECK.allowedAfterIndexation)}`,
          `${formatAmount(PRICE_CHECK.charged)} − ${formatAmount(PRICE_CHECK.allowedAfterIndexation)} = ${formatAmount(PRICE_CHECK.overcharge)}`,
        ],
        conclusion: overchargeConclusion,
      },
    },
  },
  {
    id: "after-end",
    tabLabel: "Billed after the contract ended",
    contract: { title: "Security Agreement", subtitle: "Guardline Security AB" },
    invoice: { title: "Invoice 2290", subtitle: "Guardline Security · September 2026" },
    rows: [
      {
        contract: CONTRACT_END_LINE,
        invoice: { description: "Security patrol, September", amount: PERIOD_CHECK.charged, highlighted: true },
      },
    ],
    linkedRow: 0,
    reviewRow: null,
    result: {
      details: [],
      verdict: { label: "Billed outside the contract period:", amount: PERIOD_CHECK.charged },
      source: {
        reference: CONTRACT_END_LINE.reference,
        heading: CONTRACT_END_LINE.heading,
        quote: CONTRACT_END_LINE.text,
        phrase: "ends on 31 August 2026",
        calculation: ["Contract ends: 31 Aug 2026", "Invoice period: September 2026"],
        conclusion: outsidePeriodConclusion,
      },
    },
  },
  {
    id: "needs-review",
    tabLabel: "Needs review",
    contract: NORTHWIND_CONTRACT,
    invoice: NORTHWIND_INVOICE,
    rows: [
      { contract: FEE_LINE, invoice: FACILITY_SERVICES },
      { invoice: { description: "Window cleaning", amount: 900 } },
    ],
    linkedRow: null,
    reviewRow: 1,
    result: {
      details: [],
      verdict: {
        label: "Needs review",
        explanation: "No price for this line in the contract, so a person checks it instead of guessing.",
      },
    },
  },
];
```

- [ ] **Step 5: Run the tests to see them pass**

Run: `pnpm test src/content/examples.test.ts`
Expected: PASS, all tests (the 6 deadline tests and the 10 new ones).

Then run `pnpm exec tsc --noEmit` and `pnpm lint`. Both must be clean.

- [ ] **Step 6: Commit**

```bash
cd ~/contract-tracker
git add web/src/content/examples.ts web/src/content/examples.test.ts
git commit -m "$(cat <<'EOF'
Keep the invoice example figures in one tested place

The home comparison and the Invoice check page must never show different amounts.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: Tab keyboard navigation

**Files:**
- Create: `web/src/components/tab-navigation.ts`
- Test: `web/src/components/tab-navigation.test.ts`

- [ ] **Step 1: Write the failing test**

Create `web/src/components/tab-navigation.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { tabIndexAfterKey } from "./tab-navigation";

describe("tab keyboard navigation", () => {
  it("moves right and left, wrapping at the ends", () => {
    expect(tabIndexAfterKey(0, "ArrowRight", 3)).toBe(1);
    expect(tabIndexAfterKey(2, "ArrowRight", 3)).toBe(0);
    expect(tabIndexAfterKey(1, "ArrowLeft", 3)).toBe(0);
    expect(tabIndexAfterKey(0, "ArrowLeft", 3)).toBe(2);
  });

  it("jumps to the first and last tab", () => {
    expect(tabIndexAfterKey(1, "Home", 3)).toBe(0);
    expect(tabIndexAfterKey(1, "End", 3)).toBe(2);
  });

  it("ignores every other key", () => {
    expect(tabIndexAfterKey(1, "Enter", 3)).toBeNull();
    expect(tabIndexAfterKey(1, "ArrowDown", 3)).toBeNull();
  });
});
```

- [ ] **Step 2: Run it to see it fail**

Run: `pnpm test src/components/tab-navigation.test.ts`
Expected: FAIL, because `./tab-navigation` does not exist.

- [ ] **Step 3: Implement**

Create `web/src/components/tab-navigation.ts`:

```ts
export function tabIndexAfterKey(current: number, key: string, count: number): number | null {
  switch (key) {
    case "ArrowRight":
      return (current + 1) % count;
    case "ArrowLeft":
      return (current - 1 + count) % count;
    case "Home":
      return 0;
    case "End":
      return count - 1;
    default:
      return null;
  }
}
```

- [ ] **Step 4: Run it to see it pass**

Run: `pnpm test src/components/tab-navigation.test.ts`
Expected: PASS, 3 tests. Then run `pnpm exec tsc --noEmit` and `pnpm lint`.

- [ ] **Step 5: Commit**

```bash
cd ~/contract-tracker
git add web/src/components/tab-navigation.ts web/src/components/tab-navigation.test.ts
git commit -m "$(cat <<'EOF'
Follow the ARIA tabs keys for the invoice examples

Keyboard users expect arrows, Home and End to move between tabs.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: Marker style, highlighted text and the source reference

**Files:**
- Modify: `web/src/app/globals.css`
- Create: `web/src/components/highlighted-text.tsx`
- Create: `web/src/components/source-reference.tsx`

- [ ] **Step 1: Add the marker utility and the tab animation**

In `web/src/app/globals.css`, add this line inside the first `@theme { … }` block, after `--color-highlight`:

```css
  --animate-comparison-in: comparison-in 200ms ease-out;
```

Directly after that `@theme` block's closing `}`, add:

```css
@keyframes comparison-in {
  from {
    opacity: 0;
    transform: translateX(12px);
  }
}

@utility marker {
  background-image: linear-gradient(
    transparent 55%,
    rgb(242 201 76 / 0.8) 55%,
    rgb(242 201 76 / 0.8) 92%,
    transparent 92%
  );
  box-decoration-break: clone;
}
```

The marker is a low highlighter stroke over words and amounts. Gold is never used as a background area.

- [ ] **Step 2: Create `highlighted-text.tsx`**

Create `web/src/components/highlighted-text.tsx`:

```tsx
export function HighlightedText({ text, phrase }: { text: string; phrase?: string }) {
  const start = phrase ? text.indexOf(phrase) : -1;
  if (!phrase || start === -1) return <>{text}</>;
  return (
    <>
      {text.slice(0, start)}
      <span className="marker">{phrase}</span>
      {text.slice(start + phrase.length)}
    </>
  );
}
```

- [ ] **Step 3: Create `source-reference.tsx`**

Create `web/src/components/source-reference.tsx`:

```tsx
"use client";

import { useEffect, useId, useRef, useState } from "react";
import type { SourceTrail } from "@/content/examples";
import { HighlightedText } from "./highlighted-text";

export function SourceReference({ trail }: { trail: SourceTrail }) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const wrapperRef = useRef<HTMLSpanElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    function closeOnOutsidePointer(event: PointerEvent) {
      if (!wrapperRef.current?.contains(event.target as Node)) setOpen(false);
    }
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      setOpen(false);
      buttonRef.current?.focus();
    }
    document.addEventListener("pointerdown", closeOnOutsidePointer);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsidePointer);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open]);

  return (
    <span ref={wrapperRef} className="relative inline-block">
      <button
        ref={buttonRef}
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={`Source: ${trail.reference} ${trail.heading}`}
        onClick={() => setOpen((wasOpen) => !wasOpen)}
        className="rounded bg-seal px-1.5 py-[3px] font-mono text-[11.5px] font-medium text-paper hover:bg-seal/85 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-seal"
      >
        {trail.reference}
      </button>
      <span
        id={panelId}
        role="region"
        aria-label={`Source ${trail.reference}`}
        hidden={!open}
        className="absolute left-0 top-full z-20 mt-2 block w-[min(320px,calc(100vw-48px))] rounded-xl bg-sheet p-4 text-left shadow-[0_30px_50px_-28px_rgba(0,0,0,0.45),0_0_0_1px_rgba(23,25,30,0.1)] md:left-full md:top-0 md:ml-3 md:mt-0"
      >
        <span className="block font-mono text-[10.5px] uppercase tracking-[0.12em] text-ink-soft">
          Source · {trail.reference} {trail.heading}
        </span>
        <q className="mt-1.5 block font-serif text-[15px] leading-[1.5] text-[#2b2e33]">
          <HighlightedText text={trail.quote} phrase={trail.phrase} />
        </q>
        <span className="mt-3 block border-t border-line pt-3 font-mono text-[12.5px] leading-[1.7] text-ink-soft">
          {trail.calculation.map((step) => (
            <span key={step} className="block">
              {step}
            </span>
          ))}
        </span>
        <span className="mt-2 block text-[14px] font-medium">{trail.conclusion}</span>
      </span>
    </span>
  );
}
```

The panel is a `span` with `display: block`, so it is valid inside the inline result line in Task 4.

- [ ] **Step 4: Check the types and lint**

Run: `pnpm exec tsc --noEmit && pnpm lint`
Expected: no output beyond `$ eslint`.

- [ ] **Step 5: Commit**

```bash
cd ~/contract-tracker
git add web/src/app/globals.css web/src/components/highlighted-text.tsx web/src/components/source-reference.tsx
git commit -m "$(cat <<'EOF'
Let every figure open the clause it came from

A visitor should see the chain from source to calculation to conclusion, not take the number on trust.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: The invoice comparison section

**Files:**
- Create: `web/src/components/invoice-comparison.tsx`
- Modify: `web/src/app/page.tsx`

**Layout:**
- **From 768px up:** the outer grid has three columns (`1fr 56px 1fr`) and one row for each sheet header plus each data row. Both sheets span all rows and use `grid-rows-subgrid`, so the same row index is the same height in both sheets.
- **The wire:** a grid item in the middle column on the linked row. It reaches 20px into each sheet's 24px side padding, so it touches the sheet edges but never the text.

- [ ] **Step 1: Create the component**

Create `web/src/components/invoice-comparison.tsx`:

```tsx
"use client";

import { useRef, useState, type KeyboardEvent } from "react";
import {
  INVOICE_COMPARISONS,
  formatAmount,
  type ComparisonContractLine,
  type ComparisonInvoiceLine,
  type InvoiceComparisonExample,
} from "@/content/examples";
import { HighlightedText } from "./highlighted-text";
import { SourceReference } from "./source-reference";
import { tabIndexAfterKey } from "./tab-navigation";

const SHEET_CLASS =
  "rounded-[3px] bg-sheet px-6 py-6 shadow-[0_24px_40px_-36px_rgba(23,25,30,0.3),0_0_0_1px_rgba(23,25,30,0.05)] md:row-span-full md:grid md:grid-rows-subgrid md:gap-y-3";

export function InvoiceComparison() {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const selected = INVOICE_COMPARISONS[selectedIndex];

  function handleTabKey(event: KeyboardEvent<HTMLButtonElement>) {
    const nextIndex = tabIndexAfterKey(selectedIndex, event.key, INVOICE_COMPARISONS.length);
    if (nextIndex === null) return;
    event.preventDefault();
    setSelectedIndex(nextIndex);
    tabRefs.current[nextIndex]?.focus();
  }

  return (
    <section aria-labelledby="comparison-title" className="border-t border-line">
      <div className="page-container py-24 md:py-32">
        <h2 id="comparison-title" className="text-[clamp(34px,4.4vw,56px)] leading-[1.04]">
          Charged more than <em className="text-seal">you agreed?</em>
        </h2>
        <p className="mt-4 text-lg text-ink-soft">Pick an example. Every figure points back to the contract.</p>

        <div role="tablist" aria-label="Invoice examples" className="mt-10 flex flex-wrap gap-2">
          {INVOICE_COMPARISONS.map((example, index) => {
            const isSelected = index === selectedIndex;
            return (
              <button
                key={example.id}
                ref={(element) => {
                  tabRefs.current[index] = element;
                }}
                id={`comparison-tab-${example.id}`}
                type="button"
                role="tab"
                aria-selected={isSelected}
                aria-controls="comparison-panel"
                tabIndex={isSelected ? 0 : -1}
                onClick={() => setSelectedIndex(index)}
                onKeyDown={handleTabKey}
                className={`rounded-full border px-4 py-2 text-[14.5px] font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-seal ${
                  isSelected ? "border-ink bg-ink text-paper" : "border-line text-ink-soft hover:border-ink-faint hover:text-ink"
                }`}
              >
                {example.tabLabel}
              </button>
            );
          })}
        </div>

        <div
          id="comparison-panel"
          role="tabpanel"
          aria-labelledby={`comparison-tab-${selected.id}`}
          tabIndex={0}
          className="mt-8 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-seal"
        >
          <div key={selected.id} className="animate-comparison-in motion-reduce:animate-none">
            <ComparisonSheets example={selected} />
            <ComparisonResult example={selected} />
          </div>
        </div>
      </div>
    </section>
  );
}

function ComparisonSheets({ example }: { example: InvoiceComparisonExample }) {
  return (
    <div
      className="flex flex-col gap-4 md:grid md:grid-cols-[1fr_56px_1fr] md:gap-0"
      style={{ gridTemplateRows: `repeat(${example.rows.length + 1}, auto)` }}
    >
      <article aria-label="Contract excerpt" className={`${SHEET_CLASS} md:col-start-1`}>
        <SheetHeader title={example.contract.title} subtitle={example.contract.subtitle} />
        {example.rows.map((row, index) => (
          <div key={index} className="md:self-center">
            {row.contract && <ContractLine line={row.contract} />}
          </div>
        ))}
      </article>
      <article aria-label="Invoice" className={`${SHEET_CLASS} md:col-start-3`}>
        <SheetHeader title={example.invoice.title} subtitle={example.invoice.subtitle} />
        {example.rows.map((row, index) => (
          <div key={index} className="md:self-center">
            {row.invoice && <InvoiceLine line={row.invoice} flagged={index === example.reviewRow} />}
          </div>
        ))}
      </article>
      {example.linkedRow !== null && (
        <span
          aria-hidden="true"
          className="relative z-10 -mx-5 hidden items-center self-center md:col-start-2 md:flex"
          style={{ gridRow: example.linkedRow + 2 }}
        >
          <span className="size-[7px] flex-none rounded-full bg-seal" />
          <span className="h-[1.5px] flex-1 bg-seal" />
          <span className="size-[7px] flex-none rounded-full bg-seal" />
        </span>
      )}
    </div>
  );
}

function SheetHeader({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div className="mb-3 md:mb-0">
      <p className="font-serif text-[22px] tracking-[-0.01em]">{title}</p>
      <p className="mt-0.5 text-[11px] text-ink-faint">{subtitle}</p>
    </div>
  );
}

function ContractLine({ line }: { line: ComparisonContractLine }) {
  return (
    <p className="font-serif text-[15px] leading-[1.62] text-[#2b2e33]">
      <span className="mr-2 font-mono text-[11.5px] font-medium text-ink-faint">{line.reference}</span>
      <span className="font-medium">{line.heading}.</span> <HighlightedText text={line.text} phrase={line.highlight} />
    </p>
  );
}

function InvoiceLine({ line, flagged }: { line: ComparisonInvoiceLine; flagged: boolean }) {
  return (
    <div
      className={`-mx-2 flex items-baseline justify-between gap-4 rounded px-2 py-1 text-[14.5px] ${
        flagged ? "border border-dashed border-ink-faint" : "border border-transparent"
      }`}
    >
      <span className={line.highlighted ? "marker" : undefined}>{line.description}</span>
      <span className={`font-mono tabular-nums ${line.highlighted ? "marker" : ""}`}>{formatAmount(line.amount)}</span>
    </div>
  );
}

function ComparisonResult({ example }: { example: InvoiceComparisonExample }) {
  const { details, verdict, source } = example.result;
  return (
    <div className="mt-6 rounded-xl border border-line bg-card px-6 py-5">
      <p className="font-mono text-[10.5px] uppercase tracking-[0.12em] text-ink-faint">Example · made-up companies</p>
      {details.length > 0 && (
        <dl className="mt-3 grid max-w-md grid-cols-[1fr_auto] gap-x-6 gap-y-1 text-[14.5px] text-ink-soft">
          {details.map((detail) => (
            <div key={detail.label} className="contents">
              <dt>{detail.label}</dt>
              <dd className="text-right font-mono tabular-nums">SEK {formatAmount(detail.amount)}</dd>
            </div>
          ))}
        </dl>
      )}
      <p className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
        <span className="font-serif text-[26px] leading-tight">
          {verdict.label}
          {verdict.amount !== undefined && (
            <>
              {" "}
              <span className="marker">SEK {formatAmount(verdict.amount)}</span>
              {verdict.suffix && ` ${verdict.suffix}`}
            </>
          )}
        </span>
        {source && <SourceReference trail={source} />}
      </p>
      {verdict.explanation && <p className="mt-1 text-[15px] text-ink-soft">{verdict.explanation}</p>}
      <p className="mt-3 text-[12.5px] text-ink-faint">Amounts exclude VAT.</p>
    </div>
  );
}
```

Notes for the implementer:
- `gridTemplateRows` is inline because the row count differs per tab. Under 768px the outer element is `flex`, so the inline rows have no effect there.
- `md:row-span-full` (`grid-row: 1 / -1`) works because the rows are explicit.
- Every tab references the single panel `comparison-panel`. Only the selected tab's content is mounted, which matches the ARIA tabs pattern with one panel.

- [ ] **Step 2: Place it on the home page**

In `web/src/app/page.tsx`, add the import below the `SignatureSequence` import:

```tsx
import { InvoiceComparison } from "@/components/invoice-comparison";
```

Replace `      <SignatureSequence />` with:

```tsx
      <SignatureSequence />
      <InvoiceComparison />
```

- [ ] **Step 3: Check the types, lint and tests**

Run: `pnpm exec tsc --noEmit && pnpm lint && pnpm test`
Expected: tsc and lint are clean. All tests pass (30 before this plan, plus 13 new ones).

- [ ] **Step 4: Look at it**

Make sure the dev server is running (see Conventions). With Playwright, at 1280 × 900:
1. Open `http://localhost:3000/` and scroll to "Charged more than you agreed?".
2. Take a screenshot of each tab.

Check:
- The §6 row and the "Price adjustment" row are level, and the wire meets both sheet edges.
- The "Billed after the contract ended" tab has one wired row.
- The "Needs review" tab has no wire, and "Window cleaning" has a dashed outline.

If the rows are not level, check in DevTools that both `article` elements have `grid-template-rows: subgrid`.

- [ ] **Step 5: Commit**

```bash
cd ~/contract-tracker
git add web/src/components/invoice-comparison.tsx web/src/app/page.tsx
git commit -m "$(cat <<'EOF'
Show on the home page how a wrong invoice is caught

Three cases side by side with the contract make the invoice check concrete, before any report or terms.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 5: Invoice check page reads the shared figures

**Files:**
- Modify: `web/src/app/services/invoice-check/page.tsx`

- [ ] **Step 1: Import the figures**

In `web/src/app/services/invoice-check/page.tsx`, add below the `ServicePage` import:

```tsx
import { PRICE_CHECK, formatAmount } from "@/content/examples";
```

- [ ] **Step 2: Build the example rows from them**

Replace the whole `rows: [ … ],` array inside `example={{ … }}` with:

```tsx
        rows: [
          { label: "Agreed monthly fee", value: `SEK ${formatAmount(PRICE_CHECK.monthlyFee)}` },
          {
            label: `Allowed after indexation, capped at ${PRICE_CHECK.capPercent} %`,
            value: `SEK ${formatAmount(PRICE_CHECK.allowedAfterIndexation)}`,
          },
          {
            label: "Charged",
            value: `SEK ${formatAmount(PRICE_CHECK.charged)} (+${PRICE_CHECK.chargedIncreasePercent} %)`,
          },
          {
            label: "Overcharge",
            value: `SEK ${formatAmount(PRICE_CHECK.overcharge)} a month, excluding VAT`,
            highlighted: true,
          },
          { label: "Source", value: "Contract §6 Price adjustment" },
        ],
```

The rendered text stays exactly the same as before.

- [ ] **Step 3: Check it renders the same**

Run: `pnpm exec tsc --noEmit && pnpm lint`. Then run:

```bash
curl -s http://localhost:3000/services/invoice-check | grep -o 'SEK[^<]*' | sort -u
```

Expected (`&nbsp;` may print as a non-breaking space):
- `SEK 4,200`
- `SEK 4,326`
- `SEK 4,456 (+6.1 %)`
- `SEK 130 a month, excluding VAT`

- [ ] **Step 4: Commit**

```bash
cd ~/contract-tracker
git add web/src/app/services/invoice-check/page.tsx
git commit -m "$(cat <<'EOF'
Read the Invoice check example from the shared figures

An amount can no longer differ between the home page and the service page.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 6: Verification

No new code is written in this task. Fix anything that fails in the task that owns the file, then commit the fix separately.

- [ ] **Step 1: Run the full checks**

Run: `cd ~/contract-tracker/web && pnpm exec tsc --noEmit && pnpm lint && pnpm test`
Expected: everything is clean, and 43 tests pass.

- [ ] **Step 2: Desktop, 1280 × 900**

With Playwright:
- **Rows and wire:** screenshot all three tabs and confirm what Task 4, Step 4 lists.
- **Keyboard on the tabs:**
  1. Tab onto the selected tab.
  2. Press `ArrowRight` twice, then `ArrowRight` again: it wraps back to the first tab. `End` and `Home` jump to the ends.
  3. Focus follows the selection. Only the selected tab has `tabindex="0"`.
- **Source panel:**
  1. Tab to the `§6` badge and press `Enter`. The panel opens, `aria-expanded="true"`, and the panel shows the quote with "capped at 3 % a year" in yellow, `4,200 × 1.03 = 4,326`, `4,456 − 4,326 = 130` and "Overcharge SEK 130 a month".
  2. Press `Escape`. The panel closes and focus returns to the badge.
  3. Open it again, then click outside it. It closes.
- **No horizontal scroll:** `document.documentElement.scrollWidth === document.documentElement.clientWidth`.
- **Console:** no errors.

- [ ] **Step 3: Mobile, 390 × 844**

- **Layout:** the sheets stack, there is no wire, and the linked rows keep their yellow highlight.
- **Tabs:** the tab buttons wrap onto at most two lines.
- **Source panel:** it opens below the badge and stays inside the viewport. Check that `getBoundingClientRect().right` is at most 390.
- **No horizontal scroll** and no console errors.

- [ ] **Step 4: Reduced motion**

Emulate `prefers-reduced-motion: reduce` and switch tabs. The content changes with no slide, and the computed `animation-name` on the panel content is `none`.

- [ ] **Step 5: Hand over**

Report to the owner:
- the screenshots
- the decisions listed under "Deliberate choices where the spec is silent"

Do not merge to `main` or push without asking.
