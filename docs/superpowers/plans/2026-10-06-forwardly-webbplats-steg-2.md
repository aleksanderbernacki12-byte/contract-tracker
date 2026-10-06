# Forwardly website v2, step 2: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the three service pages the Services menu already links to (`/services/contract-deadlines`, `/services/invoice-check`, `/services/revenue-check`), and let Revenue check pre-tick its interest box on `/free-check`.

**Architecture:**
- One Server Component, `ServicePage`, renders the shared structure from the spec:
  - heading and one paragraph
  - three short steps
  - an example answer
  - limits
  - a closing button to `/free-check`
- The two available services are thin `page.tsx` files that pass their copy to `ServicePage`.
- Revenue check is its own small "Coming soon" page. Its button links to `/free-check?interest=revenue-check`, which ticks the Revenue check box.
- A Vitest guard checks that every linked service in the menu has a page, so the menu cannot link to a 404 again.

**Tech Stack:**
- Next.js 16.3 (App Router, Turbopack), React 19.2, Tailwind CSS 4
- Vitest
- Playwright MCP, for visual checks

**Spec:** `docs/superpowers/specs/2026-10-06-forwardly-webbplats-design.md`. See the sections "Ordning" (steg 2) and "Textregler".

**Conventions for every task:**
- **Where to run commands:** web commands run from `~/contract-tracker/web`. Git commands run from `~/contract-tracker`.
- **Branch:** work on `website-v2-step-2`. Create it from `main` in Task 1.
- **After every code change:**
  - `pnpm exec tsc --noEmit` must print nothing.
  - `pnpm lint` must print nothing after `$ eslint`.
- **Before editing:** `web/AGENTS.md` says this Next.js version may differ from training data. When unsure about a Next API (for example `PageProps` or `searchParams`), read `web/node_modules/next/dist/docs/` first.
- **Language:** all site copy is in English, exactly as written in this plan. Code identifiers are descriptive with no abbreviations. No comments unless the *why* is non-obvious.
- **Copy rules (from the spec):**
  - Promise only what is verified.
  - The examples are marked "Example" and say the companies are made up.
  - Index checks are Swedish CPI only.
  - Do not change the copy without asking.
- **Commits:**
  - The message explains *why*.
  - End every message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  - Stage files by name, never `git add -A`, and never stage `web/AGENTS.md`.
- **Dev server:** `pnpm dev --port 3000`, started in the background. Check whether it is already running first, with `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/`.

**Where the copy comes from:** it is checked against the working code and results.
- **Contract deadlines** (`docs/spike-resultat.md`, `src/contract_tracker/mailbot/contract_text.py`, `src/contract_tracker/date_engine.py`):
  - It reads PDFs with a text layer and `.txt` files, and rejects scanned PDFs.
  - Holidays follow the Swedish calendar.
  - Unclear contracts go to review.
- **Invoice check** (`docs/superpowers/specs/2026-10-02-faktura-mot-avtal-design.md`, `src/contract_tracker/invoices/`):
  - It checks price against the contract, index increases with caps, and billing outside the contract period.
  - The index is Swedish CPI only.
  - Amounts are compared excluding VAT. Quantities, VAT, discounts and Peppol are out of scope.
- **The example dates and amounts match the hero scene:**
  - Notice is due 29 Sep 2028, because 30 Sep 2028 is a Saturday.
  - The price rises 6.1 % against a 3 % cap: SEK 4,200 becomes SEK 4,456 against an allowed SEK 4,326, so the overcharge is SEK 130.

---

## File structure

| File | Responsibility |
|---|---|
| `web/src/components/service-page.tsx` | Shared layout for an available service: intro, steps, example, limits, closing CTA |
| `web/src/app/services/contract-deadlines/page.tsx` | Contract deadlines copy and metadata |
| `web/src/app/services/invoice-check/page.tsx` | Invoice check copy and metadata |
| `web/src/app/services/revenue-check/page.tsx` | Revenue check "Coming soon" page |
| `web/src/app/free-check/page.tsx` | Reads `?interest=revenue-check` (modified) |
| `web/src/components/pilot-request-form.tsx` | Takes `revenueCheckInterest` to pre-tick the box (modified) |
| `web/src/components/services.test.ts` | Guard: every linked service has a page |

---

### Task 1: The shared service page layout

**Files:**
- Create: `web/src/components/service-page.tsx`

- [ ] **Step 1: Create the branch**

Run from `~/contract-tracker`:
```bash
git switch -c website-v2-step-2
```

- [ ] **Step 2: Create the component**

`web/src/components/service-page.tsx`:
```tsx
import Link from "next/link";
import type { ReactNode } from "react";

export type ServiceStep = { title: string; text: string };
export type ExampleRow = { label: string; value: string; highlighted?: boolean };

type ServicePageProps = {
  eyebrow: string;
  title: ReactNode;
  intro: string;
  steps: readonly ServiceStep[];
  example: { heading: string; rows: readonly ExampleRow[]; note: string };
  limits: readonly string[];
  closingTitle: string;
};

const sectionTitleClass = "text-[clamp(28px,3vw,40px)] leading-[1.1]";

export function ServicePage({ eyebrow, title, intro, steps, example, limits, closingTitle }: ServicePageProps) {
  return (
    <>
      <section className="page-container py-20 md:py-28">
        <p className="font-mono text-[12px] uppercase tracking-[0.12em] text-ink-soft">{eyebrow}</p>
        <h1 className="mt-4 max-w-[14em] text-[clamp(40px,5.4vw,72px)] leading-[1.02]">{title}</h1>
        <p className="mt-6 max-w-[34em] text-lg text-ink-soft">{intro}</p>
      </section>

      <section aria-labelledby="how-it-works" className="border-t border-line">
        <div className="page-container py-20 md:py-24">
          <h2 id="how-it-works" className={sectionTitleClass}>
            How it works
          </h2>
          <ol className="mt-10 grid gap-10 md:grid-cols-3 md:gap-12">
            {steps.map((step, index) => (
              <li key={step.title} className="border-t border-ink/15 pt-5">
                <p className="font-mono text-[12px] tracking-[0.12em] text-ink-soft">
                  0{index + 1} / 0{steps.length}
                </p>
                <p className="mt-3 font-serif text-2xl font-light">{step.title}</p>
                <p className="mt-2 text-[15.5px] text-ink-soft">{step.text}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section aria-labelledby="what-you-get" className="border-t border-line">
        <div className="page-container grid gap-10 py-20 md:grid-cols-[0.8fr_1.2fr] md:gap-16 md:py-24">
          <div>
            <h2 id="what-you-get" className={sectionTitleClass}>
              What you get back
            </h2>
            <p className="mt-4 max-w-[24em] text-ink-soft">{example.note}</p>
          </div>
          <figure className="rounded-2xl border border-line bg-card p-6 md:p-8">
            <figcaption className="font-mono text-[11px] uppercase tracking-[0.12em] text-ink-faint">
              Example reply
            </figcaption>
            <p className="mt-3 font-serif text-xl">{example.heading}</p>
            <dl className="mt-5 divide-y divide-line text-[15px]">
              {example.rows.map((row) => (
                <div key={row.label} className="flex flex-wrap justify-between gap-x-6 gap-y-1 py-3">
                  <dt className="text-ink-soft">{row.label}</dt>
                  <dd
                    className={
                      row.highlighted
                        ? "box-decoration-clone bg-[linear-gradient(transparent_58%,var(--color-highlight)_58%)] px-1 font-medium"
                        : ""
                    }
                  >
                    {row.value}
                  </dd>
                </div>
              ))}
            </dl>
          </figure>
        </div>
      </section>

      <section aria-labelledby="where-it-stops" className="border-t border-line">
        <div className="page-container grid gap-10 py-20 md:grid-cols-[0.8fr_1.2fr] md:gap-16 md:py-24">
          <h2 id="where-it-stops" className={sectionTitleClass}>
            Where it stops
          </h2>
          <ul className="grid gap-3 text-[15.5px] text-ink-soft">
            {limits.map((limit) => (
              <li key={limit} className="border-l-2 border-line pl-3">
                {limit}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="border-t border-line">
        <div className="page-container py-24 text-center md:py-32">
          <h2 className="text-[clamp(32px,4vw,52px)] leading-[1.05]">{closingTitle}</h2>
          <p className="mt-4 text-lg text-ink-soft">Free during the pilot. A personal reply within two working days.</p>
          <Link
            href="/free-check"
            className="mt-8 inline-block rounded-lg bg-ink px-6 py-3.5 text-[15px] font-medium text-paper hover:bg-ink/85"
          >
            Request a free check
          </Link>
        </div>
      </section>
    </>
  );
}
```

- [ ] **Step 3: Type-check and lint**

Run: `pnpm exec tsc --noEmit && pnpm lint`
Expected: clean.

- [ ] **Step 4: Commit**

```bash
git add web/src/components/service-page.tsx
git commit -m "$(cat <<'EOF'
Give every service page the same calm structure

Visitors comparing tools should find the same five parts in the same
order: what it is, how it works, an example answer, where it stops, and
the free check.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: The Contract deadlines page

**Files:**
- Create: `web/src/app/services/contract-deadlines/page.tsx`

- [ ] **Step 1: Create the page**

`web/src/app/services/contract-deadlines/page.tsx`:
```tsx
import type { Metadata } from "next";
import { ServicePage } from "@/components/service-page";

export const metadata: Metadata = {
  title: "Contract deadlines — Forwardly",
  description: "Forward a signed contract and get the last day to give notice in your calendar, checked against the clause.",
};

export default function ContractDeadlinesPage() {
  return (
    <ServicePage
      eyebrow="Contract deadlines"
      title={
        <>
          Never miss a <em className="text-seal">notice date.</em>
        </>
      }
      intro="Forward a signed contract. We find the term, the renewal and the notice period, work out the last day you can give notice, and put it in your calendar."
      steps={[
        { title: "Forward the contract.", text: "Email the signed PDF as it is. No login, no new tool." },
        {
          title: "We read the clauses.",
          text: "Term, renewal, notice period and extension options, each tied to the sentence it came from.",
        },
        {
          title: "Software sets the date.",
          text: "Plain code counts the months, moves the date off weekends and public holidays, and sends the invite.",
        },
      ]}
      example={{
        heading: "Service Agreement · Northwind Facilities",
        rows: [
          { label: "Term", value: "3 years from 1 Jan 2026" },
          { label: "Renewal", value: "12 months at a time, unless terminated" },
          { label: "Notice period", value: "3 months before the end of the term" },
          { label: "Last day to give notice", value: "Fri 29 Sep 2028", highlighted: true },
          { label: "Source", value: "§4.2 Termination" },
        ],
        note: "A short summary and calendar invites. When the date falls on a weekend or holiday, it moves to the working day before. The companies in this example are made up.",
      }}
      limits={[
        "Reads PDFs with selectable text and plain text. Scanned contracts are not supported yet.",
        "Contracts in English and Swedish.",
        "Public holidays follow the Swedish calendar for now.",
        "When a clause is unclear, a person replies with what is unclear instead of guessing a date.",
        "It is not legal advice.",
      ]}
      closingTitle="Start with one contract."
    />
  );
}
```

- [ ] **Step 2: Type-check, lint and load the page**

Run: `pnpm exec tsc --noEmit && pnpm lint`. It must be clean.
Then run `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/services/contract-deadlines`.
Expected: `200`.

- [ ] **Step 3: Commit**

```bash
git add web/src/app/services/contract-deadlines/page.tsx
git commit -m "$(cat <<'EOF'
Explain contract deadlines on its own page, limits included

The landing page stays calm; visitors who want detail get the steps, a
worked example and an honest list of what the tool does not read yet.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: The Invoice check page

**Files:**
- Create: `web/src/app/services/invoice-check/page.tsx`

- [ ] **Step 1: Create the page**

`web/src/app/services/invoice-check/page.tsx`:
```tsx
import type { Metadata } from "next";
import { ServicePage } from "@/components/service-page";

export const metadata: Metadata = {
  title: "Invoice check — Forwardly",
  description: "Forward an invoice and its contract. We check every price against what you signed and give you the exact amount when it is off.",
};

export default function InvoiceCheckPage() {
  return (
    <ServicePage
      eyebrow="Invoice check"
      title={
        <>
          Charged more than <em className="text-seal">you agreed?</em>
        </>
      }
      intro="Forward an invoice together with the contract behind it. We check every price against what you signed and tell you the exact amount when something is off."
      steps={[
        { title: "Forward both documents.", text: "The invoice and the contract it bills under, in one email." },
        {
          title: "We match each line.",
          text: "Every invoice line is tied to a price in the contract and the sentence it came from.",
        },
        {
          title: "Software does the maths.",
          text: "Plain code recomputes the allowed price, index increases and caps included, and compares it with what you were charged.",
        },
      ]}
      example={{
        heading: "Invoice 4471 · Northwind Facilities · March 2026",
        rows: [
          { label: "Agreed monthly fee", value: "SEK 4,200" },
          { label: "Allowed after indexation, capped at 3 %", value: "SEK 4,326" },
          { label: "Charged", value: "SEK 4,456 (+6.1 %)" },
          { label: "Overcharge", value: "SEK 130 a month, excluding VAT", highlighted: true },
          { label: "Source", value: "Contract §6 Price adjustment" },
        ],
        note: "One line per deviation, with the amount and the clause. When everything matches, we say so. The companies in this example are made up.",
      }}
      limits={[
        "Checks prices, index increases and billing for periods after the contract ended. Quantities, VAT, discounts and volume terms are not checked.",
        "Index clauses are checked against Swedish CPI only.",
        "Reads PDFs with selectable text and plain text. Scanned invoices and e-invoices are not supported yet.",
        "Partial periods and unclear price terms go to a person instead of being guessed.",
      ]}
      closingTitle="Send one invoice and its contract."
    />
  );
}
```

- [ ] **Step 2: Type-check, lint and load the page**

Run: `pnpm exec tsc --noEmit && pnpm lint`. It must be clean.
Then run `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/services/invoice-check`.
Expected: `200`.

- [ ] **Step 3: Commit**

```bash
git add web/src/app/services/invoice-check/page.tsx
git commit -m "$(cat <<'EOF'
Explain invoice check on its own page, with its Swedish CPI limit stated

The tool only checks what the spike verified, so the page names the
exact checks and says plainly that indexation is Swedish CPI only.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: The Revenue check page and the interest link

**Files:**
- Create: `web/src/app/services/revenue-check/page.tsx`
- Modify: `web/src/components/pilot-request-form.tsx`
- Modify: `web/src/app/free-check/page.tsx`

- [ ] **Step 1: Let the form pre-tick Revenue check**

In `web/src/components/pilot-request-form.tsx`, replace the `checkOptions` constant and the function signature:
```tsx
const checkOptions = [
  { value: "contract-deadlines", label: "Contract deadlines" },
  { value: "invoice-check", label: "Invoice against contract" },
  { value: "revenue-check", label: "Revenue check (coming soon): I’m interested" },
];

export function PilotRequestForm({ revenueCheckInterest }: { revenueCheckInterest: boolean }) {
```
In the checkbox `<input>`, replace `defaultChecked={option.defaultChecked}` with:
```tsx
defaultChecked={option.value === "revenue-check" ? revenueCheckInterest : true}
```
Leave everything else in the file unchanged.

- [ ] **Step 2: Read the query on `/free-check`**

In `web/src/app/free-check/page.tsx`:
- Replace `export default function FreeCheckPage() {` with:
```tsx
export default async function FreeCheckPage({ searchParams }: PageProps<"/free-check">) {
  const { interest } = await searchParams;
```
- Replace `<PilotRequestForm />` with:
```tsx
<PilotRequestForm revenueCheckInterest={interest === "revenue-check"} />
```
`PageProps` is the global route helper that Next 16 generates, in the same way `LayoutProps` is used in `layout.tsx`. If `tsc` cannot find it, read `web/node_modules/next/dist/docs/` for the current page props type and use that.

- [ ] **Step 3: Create the Revenue check page**

`web/src/app/services/revenue-check/page.tsx`:
```tsx
import type { Metadata } from "next";
import Link from "next/link";

export const metadata: Metadata = {
  title: "Revenue check — Forwardly",
  description: "Coming soon: find the price increases your customer contracts allow but your invoices never charged.",
};

const plannedChecks = [
  "Index increases your customer contracts allow but you have not invoiced.",
  "Minimum commitments your customers have not been billed for.",
];

export default function RevenueCheckPage() {
  return (
    <section className="page-container grid gap-12 py-20 md:grid-cols-[1.1fr_0.9fr] md:py-28">
      <div>
        <p className="font-mono text-[12px] uppercase tracking-[0.12em] text-ink-soft">
          Revenue check{" "}
          <span className="ml-1 rounded-full bg-highlight/40 px-2 py-0.5 font-sans text-[11px] normal-case tracking-normal text-ink">
            Coming soon
          </span>
        </p>
        <h1 className="mt-4 max-w-[12em] text-[clamp(40px,5.4vw,72px)] leading-[1.02]">
          Charging less than <em className="text-seal">you could?</em>
        </h1>
        <p className="mt-6 max-w-[32em] text-lg text-ink-soft">
          Customer contracts often allow increases that never reach the invoice. Revenue check will find them.
        </p>
      </div>
      <div className="self-end rounded-2xl border border-line bg-card p-7">
        <h2 className="text-[26px] leading-[1.15]">What it will look for</h2>
        <ul className="mt-5 grid gap-3 text-[15.5px] text-ink-soft">
          {plannedChecks.map((check) => (
            <li key={check} className="border-l-2 border-highlight pl-3">
              {check}
            </li>
          ))}
        </ul>
        <p className="mt-6 text-[14px] text-ink-faint">
          It is not built yet. Tell us you are interested and we will let you know when you can try it.
        </p>
        <Link
          href="/free-check?interest=revenue-check"
          className="mt-6 inline-block rounded-lg bg-ink px-5 py-3 text-[14.5px] font-medium text-paper hover:bg-ink/85"
        >
          Register interest
        </Link>
      </div>
    </section>
  );
}
```

- [ ] **Step 4: Type-check, lint and load the pages**

Run: `pnpm exec tsc --noEmit && pnpm lint`. It must be clean.
Then run:
```bash
for path in /services/revenue-check "/free-check?interest=revenue-check" /free-check; do curl -s -o /dev/null -w "%{http_code} $path\n" "http://localhost:3000$path"; done
```
Expected: `200` for all three.

- [ ] **Step 5: Commit**

```bash
git add web/src/app/services/revenue-check/page.tsx web/src/components/pilot-request-form.tsx web/src/app/free-check/page.tsx
git commit -m "$(cat <<'EOF'
Let visitors register interest in Revenue check before it exists

The page says plainly that it is not built, and its button pre-ticks the
interest box on the pilot form, so the box measures real intent.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 5: Guard against dead menu links, then verify in the browser

**Files:**
- Test: `web/src/components/services.test.ts`
- Modify: only the files the checks show are wrong

- [ ] **Step 1: Write the guard test**

`web/src/components/services.test.ts`:
```ts
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { SERVICES } from "./services";

const appDirectory = fileURLToPath(new URL("../app", import.meta.url));

describe("Services menu", () => {
  it("links only to pages that exist", () => {
    const missingPages = SERVICES.flatMap((service) =>
      service.href !== null && !existsSync(`${appDirectory}${service.href}/page.tsx`) ? [service.href] : [],
    );
    expect(missingPages).toEqual([]);
  });
});
```

- [ ] **Step 2: Check that the guard can fail, then that it passes**

Run from `~/contract-tracker`:
```bash
mv web/src/app/services/revenue-check web/src/app/services/revenue-check-moved
(cd web && pnpm test)
mv web/src/app/services/revenue-check-moved web/src/app/services/revenue-check
(cd web && pnpm test)
```
Expected:
- **First run:** FAIL, with `missingPages` containing `"/services/revenue-check"`.
- **Second run:** PASS, with 12 tests passed (11 timeline and 1 guard).

Then run `git status --short`. It must show only the new test file.

- [ ] **Step 3: Check the pages in the browser**

With the Playwright MCP, check each page at 1280 × 900 and again at 390 × 844. The pages are:
- `/services/contract-deadlines`
- `/services/invoice-check`
- `/services/revenue-check`

Take a full-page screenshot of each and check:
- Every section from the plan is present, in order. Revenue check has its own short layout.
- The highlighted example row has the yellow highlighter band.
- At 1280 the example card and the limits sit in two columns. At 390 everything is one column with nothing clipped.
- `document.documentElement.scrollWidth` equals the viewport width.

- [ ] **Step 4: Check the interest link and the menu**

At 1280 × 900:
- **Interest link:** on `/services/revenue-check`, click "Register interest". The URL becomes `/free-check?interest=revenue-check` and the `revenue-check` checkbox is checked. Go to `/free-check` directly: the box is unchecked and the other two are checked.
- **Menu:** hover "Services" and click "Invoice check". The page loads with the h1 "Charged more than you agreed?".

Then run `browser_console_messages` at level `error`. Expected: 0 errors.

- [ ] **Step 5: Production build**

Run from `web/`: `pnpm build`
Expected: the build succeeds and lists:
- the three `/services/...` routes as static
- `/free-check` as dynamic, because it reads `searchParams`

If the build refuses to run while the dev server is up, stop the dev server, build, and start it again.

- [ ] **Step 6: Fix what failed, then re-run the affected checks**

For every failed check, fix the cause in the relevant file. Then run `pnpm exec tsc --noEmit && pnpm lint && pnpm test` and repeat only the failed checks. Do not change the copy. If a check fails because of the copy, report it instead.

- [ ] **Step 7: Commit**

```bash
git add web/src/components/services.test.ts <any files changed in Step 6, by name>
git commit -m "$(cat <<'EOF'
Fail the tests when the Services menu links to a page that does not exist

Every menu link 404ed after step 1; this guard keeps future menu entries
from shipping ahead of their pages.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```
