# Home page redesign, step 3: report, trust, terms and closing Implementation Plan

> **For agentic workers:** Execute inline with superpowers:executing-plans (the owner prefers no subagents). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Finish the home page below the invoice comparison, in the spec's order:
1. photo band (placeholder)
2. example report (`#example`)
3. ink-blue trust section
4. pilot terms
5. closing

"See an example" in the hero then links to `#example`.

**Architecture:**
- **Data:** the report's figures come from `web/src/content/examples.ts`, built from the same constants as the comparison, and tests tie the two together.
- **Components:** every new section is a server component. The report's §-badges reuse the client `SourceReference` from step 2.
- **Photo:** the photo band is a gradient placeholder until the owner approves a Higgsfield photo (spec step 4).

**Tech Stack:** Next.js 16.3 (App Router), React 19.2, Tailwind CSS 4, Vitest, Playwright MCP.

**Spec:** `docs/superpowers/specs/2026-10-07-startsida-dokumentsekvens-design.md`, sections 3–7, "Källhänvisningar" and "Verifiering". The prototype `.superpowers/brainstorm/21712-1791327617/content/home-v2-a4.html` (gitignored) shows the intended look.

**Conventions for every task:**
- **Same conventions as step 2:** `docs/superpowers/plans/2026-10-07-startsida-steg-2-fakturajamforelse.md`, "Conventions for every task".
- **Branch:** `home-closing-sections`.
- **After every code change:** `pnpm exec tsc --noEmit` and `pnpm lint` must be clean.
- **Copy:** exactly as written here.

**Deliberate choices where the spec is silent:**
- **The report on phones:** each row becomes a small grid (line, then charged and status, then what the contract allows). It is not a scrolling table, because a scroll container would clip the § panel.
- **The §2 badge in the report:** its chain is "Charged: 4,200 / Contract allows: 4,200 → Verified".
- **The yellow mark in "Start with *one contract.*":** it covers the words, not the full stop.
- **Retention "30 days":** this is the spec's copy. The purge has still not run against real Gmail, which is a launch blocker in the website spec. The site is not deployed, so the copy stays.

---

## File structure

| File | Status | Responsibility |
|---|---|---|
| `web/src/content/examples.ts` | modify | Adds `REVIEW_CHECK`, `PRICE_ADJUSTMENT_TRAIL`, `CHECK_REPORT` and their types. |
| `web/src/content/examples.test.ts` | modify | Ties the report to the comparison figures. |
| `web/src/components/photo-band.tsx` | create | Full-width band with the gradient placeholder. |
| `web/src/components/example-report.tsx` | create | The `#example` check report. |
| `web/src/components/trust-section.tsx` | create | Ink-blue two-column section with three illustrated layers. |
| `web/src/components/pilot-terms.tsx` | create | Four pilot facts. |
| `web/src/app/page.tsx` | modify | New section order and the new closing. |
| `web/src/components/signature/hero-copy.tsx` | modify | "See an example" → `#example`. |

---

### Task 1: Report data

**Files:**
- Modify: `web/src/content/examples.ts`
- Test: `web/src/content/examples.test.ts`

- [ ] **Step 1: Create the branch**

```bash
cd ~/contract-tracker && git checkout main && git checkout -b home-closing-sections
```

- [ ] **Step 2: Write the failing tests**

In `web/src/content/examples.test.ts`, change the import to:

```ts
import {
  CHECK_REPORT,
  DEADLINE_EXAMPLE,
  INVOICE_COMPARISONS,
  PERIOD_CHECK,
  PRICE_CHECK,
  formatAmount,
  keyPhrasesOf,
} from "./examples";
```

Append:

```ts
describe("the check report", () => {
  const lines = CHECK_REPORT.lines;

  it("charges what invoice 4471 shows in the comparisons", () => {
    const invoiceLines = INVOICE_COMPARISONS.filter((example) => example.invoice.title === "Invoice 4471").flatMap(
      (example) => example.rows.flatMap((row) => (row.invoice ? [row.invoice] : [])),
    );
    for (const line of lines) {
      expect(invoiceLines).toContainEqual(expect.objectContaining({ description: line.description, amount: line.charged }));
    }
  });

  it("is over by exactly the overcharge", () => {
    const overLines = lines.filter((line) => line.status === "over");
    expect(overLines).toHaveLength(1);
    const [overLine] = overLines;
    expect(overLine.charged - (overLine.allowed ?? 0)).toBe(PRICE_CHECK.overcharge);
    expect(overLine.statusLabel).toBe(`Over by SEK ${formatAmount(PRICE_CHECK.overcharge)}`);
  });

  it("verifies only lines charged at what the contract allows", () => {
    for (const line of lines.filter((candidate) => candidate.status === "verified")) {
      expect(line.charged).toBe(line.allowed);
    }
  });

  it("sends exactly the unpriced lines to review", () => {
    for (const line of lines) {
      expect(line.allowed === null).toBe(line.status === "needs-review");
    }
  });

  it("quotes every report source word for word", () => {
    const contractLines = INVOICE_COMPARISONS.flatMap((example) =>
      example.rows.flatMap((row) => (row.contract ? [row.contract] : [])),
    );
    for (const line of lines) {
      if (!line.source) continue;
      expect(contractLines).toContainEqual(
        expect.objectContaining({ reference: line.source.reference, text: line.source.quote }),
      );
      expect(line.source.quote).toContain(line.source.phrase);
    }
  });
});
```

- [ ] **Step 3: Run the tests to see them fail**

Run: `cd ~/contract-tracker/web && pnpm test src/content/examples.test.ts`
Expected: FAIL, because `CHECK_REPORT` is not exported.

- [ ] **Step 4: Share the window cleaning amount and the §6 trail**

In `web/src/content/examples.ts`, directly after the `PERIOD_CHECK` constant, add:

```ts
export const REVIEW_CHECK = { windowCleaning: 900 } as const;
```

Replace `{ invoice: { description: "Window cleaning", amount: 900 } },` with:

```ts
      { invoice: { description: "Window cleaning", amount: REVIEW_CHECK.windowCleaning } },
```

Directly before `export const INVOICE_COMPARISONS`, add:

```ts
export const PRICE_ADJUSTMENT_TRAIL: SourceTrail = {
  reference: PRICE_ADJUSTMENT_LINE.reference,
  heading: PRICE_ADJUSTMENT_LINE.heading,
  quote: PRICE_ADJUSTMENT_LINE.text,
  phrase: `capped at ${PRICE_CHECK.capPercent} % a year`,
  calculation: [
    `${formatAmount(PRICE_CHECK.monthlyFee)} × ${((100 + PRICE_CHECK.capPercent) / 100).toFixed(2)} = ${formatAmount(PRICE_CHECK.allowedAfterIndexation)}`,
    `${formatAmount(PRICE_CHECK.charged)} − ${formatAmount(PRICE_CHECK.allowedAfterIndexation)} = ${formatAmount(PRICE_CHECK.overcharge)}`,
  ],
  conclusion: overchargeConclusion,
};
```

In the `over-price` example, replace the whole inline `source: { reference: PRICE_ADJUSTMENT_LINE.reference, … conclusion: overchargeConclusion, },` object with:

```ts
      source: PRICE_ADJUSTMENT_TRAIL,
```

- [ ] **Step 5: Add the report**

Append to `web/src/content/examples.ts`:

```ts
const FEE_TRAIL: SourceTrail = {
  reference: FEE_LINE.reference,
  heading: FEE_LINE.heading,
  quote: FEE_LINE.text,
  phrase: `SEK ${formatAmount(PRICE_CHECK.monthlyFee)}`,
  calculation: [
    `Charged: ${formatAmount(PRICE_CHECK.monthlyFee)}`,
    `Contract allows: ${formatAmount(PRICE_CHECK.monthlyFee)}`,
  ],
  conclusion: "Verified",
};

export type ReportStatus = "verified" | "over" | "needs-review";

export type ReportLine = {
  description: string;
  charged: number;
  allowed: number | null;
  basis: string;
  source?: SourceTrail;
  status: ReportStatus;
  statusLabel: string;
};

export type CheckReport = {
  invoice: string;
  against: string;
  period: string;
  lines: readonly ReportLine[];
  signoff: string;
};

export const CHECK_REPORT: CheckReport = {
  invoice: `${NORTHWIND_INVOICE.title} · Northwind Facilities`,
  against: "Service Agreement, Dec 2025",
  period: "March 2026",
  lines: [
    {
      description: FACILITY_SERVICES.description,
      charged: PRICE_CHECK.monthlyFee,
      allowed: PRICE_CHECK.monthlyFee,
      basis: "Monthly fee",
      source: FEE_TRAIL,
      status: "verified",
      statusLabel: "Verified",
    },
    {
      description: `Price adjustment +${PRICE_CHECK.chargedIncreasePercent} %`,
      charged: PRICE_CHECK.chargedAdjustment,
      allowed: PRICE_CHECK.allowedAdjustment,
      basis: `CPI, capped at ${PRICE_CHECK.capPercent} %`,
      source: PRICE_ADJUSTMENT_TRAIL,
      status: "over",
      statusLabel: `Over by SEK ${formatAmount(PRICE_CHECK.overcharge)}`,
    },
    {
      description: "Window cleaning",
      charged: REVIEW_CHECK.windowCleaning,
      allowed: null,
      basis: "No price for this in the contract",
      status: "needs-review",
      statusLabel: "Needs review",
    },
  ],
  signoff:
    "The window cleaning line has no price in the contract, so we flagged it instead of guessing. Ask Northwind which agreement it falls under.",
};
```

- [ ] **Step 6: Run the tests to see them pass**

Run: `pnpm test && pnpm exec tsc --noEmit && pnpm lint`
Expected: 48 tests pass, and tsc and lint are clean.

- [ ] **Step 7: Commit**

```bash
cd ~/contract-tracker
git add web/src/content/examples.ts web/src/content/examples.test.ts
git commit -m "$(cat <<'EOF'
Build the example report from the same invoice figures

The report and the comparison describe the same invoice, so tests now tie them together.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: Photo band and example report

**Files:**
- Create: `web/src/components/photo-band.tsx`
- Create: `web/src/components/example-report.tsx`

- [ ] **Step 1: Create the photo band**

Create `web/src/components/photo-band.tsx`:

```tsx
export function PhotoBand() {
  return (
    <section
      aria-labelledby="photo-band-title"
      className="flex h-[480px] items-end bg-linear-to-br from-[#3a3c42] to-[#17191e] text-paper"
    >
      <div className="page-container w-full pb-16">
        <h2 id="photo-band-title" className="max-w-[9.5em] text-[clamp(36px,4.6vw,60px)] leading-[1.02]">
          For the people who read <em className="text-highlight">the fine print</em> so no one else has to.
        </h2>
      </div>
    </section>
  );
}
```

- [ ] **Step 2: Create the example report**

Create `web/src/components/example-report.tsx`:

```tsx
import { CHECK_REPORT, formatAmount, type ReportStatus } from "@/content/examples";
import { SourceReference } from "./source-reference";

const STATUS_CLASS: Record<ReportStatus, string> = {
  verified: "bg-seal/8 text-seal",
  over: "bg-highlight/55 text-ink",
  "needs-review": "text-ink-soft ring-1 ring-inset ring-ink/25",
};

const HEADER_CELL_CLASS = "pb-2.5 pr-2.5 pt-3.5 font-medium";
const BODY_CELL_CLASS = "pr-2.5 align-top md:py-4";

export function ExampleReport() {
  const report = CHECK_REPORT;
  return (
    <section id="example" aria-labelledby="example-title" className="scroll-mt-[72px]">
      <div className="page-container py-24 md:py-32">
        <div className="text-center">
          <h2 id="example-title" className="text-[clamp(34px,4.4vw,58px)] leading-[1.04]">
            What a <mark className="marker bg-transparent text-ink">checked answer</mark> looks like.
          </h2>
          <p className="mt-3 text-lg text-ink-soft">
            Every line traced to the contract. Anything unclear goes to a person.
          </p>
        </div>

        <article
          aria-label="Example check report"
          className="mx-auto mt-12 max-w-[980px] rounded-[3px] bg-sheet px-5 py-8 shadow-[0_30px_50px_-24px_rgba(0,0,0,0.28)] md:pb-9 md:pl-[88px] md:pr-12 md:pt-11"
        >
          <header className="flex flex-col gap-3 border-b-2 border-ink pb-[18px] md:flex-row md:items-start md:justify-between">
            <div>
              <p className="font-mono text-[11px] uppercase tracking-[0.12em] text-ink-soft">Check report</p>
              <p className="font-serif text-[28px] leading-tight">{report.invoice}</p>
            </div>
            <p className="text-[13px] text-ink-soft md:text-right">
              Against: {report.against}
              <br />
              Period: {report.period}
            </p>
          </header>

          <table className="mt-2 w-full border-collapse text-[14.5px] max-md:block">
            <thead className="max-md:sr-only">
              <tr className="text-left font-mono text-[11px] uppercase tracking-[0.12em] text-ink-faint">
                <th className={HEADER_CELL_CLASS}>Invoice line</th>
                <th className={HEADER_CELL_CLASS}>Charged</th>
                <th className={HEADER_CELL_CLASS}>Contract allows</th>
                <th className={HEADER_CELL_CLASS}>Status</th>
              </tr>
            </thead>
            <tbody className="max-md:block">
              {report.lines.map((line) => (
                <tr
                  key={line.description}
                  className="border-t border-line max-md:grid max-md:grid-cols-2 max-md:gap-x-4 max-md:gap-y-2 max-md:py-4"
                >
                  <td className={`${BODY_CELL_CLASS} max-md:col-span-2 max-md:font-medium`}>{line.description}</td>
                  <td className={`${BODY_CELL_CLASS} font-mono tabular-nums`}>
                    <span className="mr-1.5 font-sans text-ink-faint md:hidden">Charged</span>
                    {formatAmount(line.charged)}
                  </td>
                  <td className={`${BODY_CELL_CLASS} max-md:order-last max-md:col-span-2`}>
                    <span className="font-mono tabular-nums">
                      <span className="mr-1.5 font-sans text-ink-faint md:hidden">Contract allows</span>
                      {line.allowed === null ? "—" : formatAmount(line.allowed)}
                    </span>
                    <span className="mt-1 flex flex-wrap items-center gap-1.5 text-[12.5px] text-ink-faint">
                      {line.source && <SourceReference trail={line.source} />}
                      {line.basis}
                    </span>
                  </td>
                  <td className={BODY_CELL_CLASS}>
                    <span
                      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-[9px] py-1 text-xs font-medium before:size-[7px] before:rounded-full before:bg-current before:content-[''] ${STATUS_CLASS[line.status]}`}
                    >
                      {line.statusLabel}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <footer className="mt-6 flex flex-col gap-6 border-t border-dashed border-ink/25 pt-5 text-sm text-ink-soft md:flex-row md:items-center md:justify-between md:gap-8">
            <p>
              <b className="font-medium text-ink">Reviewed before sending.</b> {report.signoff}
            </p>
            <div
              role="img"
              aria-label="Checked: every figure verified"
              className="grid size-[82px] flex-none -rotate-10 place-items-center rounded-full border-2 border-seal text-center text-seal"
            >
              <span>
                <span className="block font-serif text-[13px] font-medium tracking-[0.08em]">CHECKED</span>
                <span className="block font-mono text-[6.5px] tracking-[0.14em]">
                  EVERY FIGURE
                  <br />
                  VERIFIED
                </span>
              </span>
            </div>
          </footer>
          <p className="mt-5 font-mono text-[10.5px] uppercase tracking-[0.12em] text-ink-faint">
            Example · made-up companies
          </p>
        </article>
      </div>
    </section>
  );
}
```

On phones the "Contract allows" cell spans both columns and comes last, so the § panel opens from the left edge and stays on screen.

- [ ] **Step 3: Check the types and lint, then commit**

Run: `pnpm exec tsc --noEmit && pnpm lint`

```bash
cd ~/contract-tracker
git add web/src/components/photo-band.tsx web/src/components/example-report.tsx
git commit -m "$(cat <<'EOF'
Show what a checked answer looks like, and who it is for

The report shows the human review in action: one line went to a person instead of being guessed.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: Trust, pilot terms, closing and page order

**Files:**
- Create: `web/src/components/trust-section.tsx`
- Create: `web/src/components/pilot-terms.tsx`
- Modify: `web/src/app/page.tsx` (full replacement)
- Modify: `web/src/components/signature/hero-copy.tsx`

- [ ] **Step 1: Create the trust section**

Create `web/src/components/trust-section.tsx`:

```tsx
import Link from "next/link";
import type { ReactNode, SVGProps } from "react";

const ILLUSTRATION_PROPS: SVGProps<SVGSVGElement> = {
  viewBox: "0 0 110 80",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.6,
  strokeLinecap: "round",
  className: "h-20 w-[110px] flex-none",
  "aria-hidden": true,
};

const LAYERS: readonly { title: string; text: string; illustration: ReactNode }[] = [
  {
    title: "AI reads every clause.",
    text: "And quotes the sentence each figure comes from.",
    illustration: (
      <svg {...ILLUSTRATION_PROPS}>
        <rect x="30" y="4" width="50" height="70" rx="2" />
        <line x1="38" y1="18" x2="72" y2="18" />
        <rect x="36" y="27" width="38" height="8" stroke="none" opacity={0.85} className="fill-highlight" />
        <line x1="38" y1="31" x2="72" y2="31" />
        <line x1="38" y1="44" x2="68" y2="44" />
        <line x1="38" y1="56" x2="60" y2="56" />
      </svg>
    ),
  },
  {
    title: "Software redoes the maths.",
    text: "Every date and amount, recomputed from the document.",
    illustration: (
      <svg {...ILLUSTRATION_PROPS}>
        <rect x="22" y="6" width="66" height="68" rx="6" />
        <line x1="22" y1="24" x2="88" y2="24" />
        <path d="M32 38 l5 5 l9 -10" className="stroke-highlight" />
        <line x1="54" y1="38" x2="78" y2="38" />
        <path d="M32 56 l5 5 l9 -10" />
        <line x1="54" y1="56" x2="74" y2="56" />
      </svg>
    ),
  },
  {
    title: "A person signs off.",
    text: "During the pilot, no answer leaves without review.",
    illustration: (
      <svg {...ILLUSTRATION_PROPS}>
        <rect x="43" y="2" width="24" height="20" rx="4" />
        <rect x="50" y="22" width="10" height="22" />
        <rect x="35" y="44" width="40" height="10" rx="3" />
        <circle cx="55" cy="68" r="10" className="stroke-highlight" />
      </svg>
    ),
  },
];

export function TrustSection() {
  return (
    <section aria-labelledby="trust-title" className="bg-seal text-paper">
      <div className="page-container grid gap-12 py-24 md:grid-cols-[1fr_1.2fr] md:gap-20 md:py-32">
        <div>
          <h2 id="trust-title" className="text-[clamp(36px,4.6vw,62px)] leading-[1.02]">
            AI proposes. Software verifies. <em className="text-highlight">A person approves.</em>
          </h2>
          <p className="mb-8 mt-5 text-lg text-paper/75">When a document is unclear, we say so instead of guessing.</p>
          <Link
            href="/security"
            className="text-[15px] font-medium underline decoration-highlight decoration-[3px] underline-offset-[6px] hover:decoration-paper"
          >
            How we handle your documents →
          </Link>
        </div>
        <ol>
          {LAYERS.map((layer) => (
            <li key={layer.title} className="flex items-center gap-6 border-t border-paper/20 py-[22px]">
              {layer.illustration}
              <div>
                <h3 className="text-2xl">{layer.title}</h3>
                <p className="mt-0.5 text-[15px] text-paper/70">{layer.text}</p>
              </div>
            </li>
          ))}
        </ol>
      </div>
    </section>
  );
}
```

- [ ] **Step 2: Create the pilot terms**

Create `web/src/components/pilot-terms.tsx`:

```tsx
const TERMS = [
  { label: "Price", value: "Free", text: "During the pilot." },
  { label: "Reply", value: "2 working days", text: "A personal answer by email." },
  { label: "Setup", value: "None", text: "No login, no new tool. Forward an email." },
  { label: "Retention", value: "30 days", text: "Then we delete your documents." },
] as const;

const TERM_BORDER_CLASS = [
  "",
  "border-l border-line pl-6",
  "border-line max-md:border-t md:border-l md:pl-6",
  "border-l border-line pl-6 max-md:border-t",
] as const;

export function PilotTerms() {
  return (
    <section aria-label="Pilot terms" className="page-container pt-24">
      <dl className="grid grid-cols-2 border-y border-line md:grid-cols-4">
        {TERMS.map((term, index) => (
          <div key={term.label} className={`py-7 pr-6 ${TERM_BORDER_CLASS[index]}`}>
            <dt className="font-mono text-xs uppercase tracking-[0.12em] text-ink-soft">{term.label}</dt>
            <dd>
              <span className="mb-1 mt-1.5 block font-serif text-[28px] font-light leading-tight tracking-[-0.02em] md:text-[34px]">
                {term.value}
              </span>
              <span className="text-[14.5px] text-ink-soft">{term.text}</span>
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
```

- [ ] **Step 3: Replace the home page**

Replace the whole of `web/src/app/page.tsx` with:

```tsx
import Link from "next/link";
import { ExampleReport } from "@/components/example-report";
import { InvoiceComparison } from "@/components/invoice-comparison";
import { PhotoBand } from "@/components/photo-band";
import { PilotTerms } from "@/components/pilot-terms";
import { SignatureSequence } from "@/components/signature/signature-sequence";
import { TrustSection } from "@/components/trust-section";

export default function HomePage() {
  return (
    <>
      <SignatureSequence />
      <InvoiceComparison />
      <PhotoBand />
      <ExampleReport />
      <TrustSection />
      <PilotTerms />

      <section className="page-container py-28 text-center md:py-32">
        <h2 className="text-[clamp(36px,4.6vw,62px)] leading-[1.04]">
          Start with <mark className="marker bg-transparent text-ink">one contract</mark>.
        </h2>
        <p className="mb-8 mt-3.5 text-lg text-ink-soft">We reply within two working days.</p>
        <Link
          href="/free-check"
          className="inline-block rounded-lg bg-ink px-6 py-3.5 text-[15px] font-medium text-paper hover:bg-ink/85"
        >
          Request a free check
        </Link>
      </section>
    </>
  );
}
```

- [ ] **Step 4: Point "See an example" at the report**

In `web/src/components/signature/hero-copy.tsx`, replace `href="/services/contract-deadlines"` with `href="#example"`.

- [ ] **Step 5: Check and commit**

Run: `pnpm exec tsc --noEmit && pnpm lint && pnpm test`
Expected: clean, 48 tests pass.

```bash
cd ~/contract-tracker
git add web/src/components/trust-section.tsx web/src/components/pilot-terms.tsx web/src/app/page.tsx web/src/components/signature/hero-copy.tsx
git commit -m "$(cat <<'EOF'
Close the home page with trust, terms and one clear next step

The visitor should know why to trust the answer and what the pilot costs before being asked to start.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: Verification

- [ ] **Step 1: Desktop, 1280 × 900**

With Playwright:
- **Screenshots:** take one of each new section.
- **"See an example":** click it in the hero. The page lands on the report heading, and the heading is not hidden under the sticky header.
- **The report's §2 and §6 badges:** each opens with Enter and closes with Escape. The §6 panel shows the same chain as the comparison.
- **Layout:** no horizontal scroll and no console errors.

- [ ] **Step 2: Mobile, 390 × 844**

- **Report rows:** each row reads line, then charged and status, then what the contract allows.
- **§ panels:** they stay within 390px.
- **Pilot terms:** they sit in two columns.
- **Trust section:** it is one column.
- **Layout:** no horizontal scroll.

- [ ] **Step 3: Reduced motion**

Emulate `prefers-reduced-motion: reduce`. All sections are visible, and there are no empty gaps.

- [ ] **Step 4: Hand over**

Report the screenshots and the deliberate choices to the owner. Ask before merging.
