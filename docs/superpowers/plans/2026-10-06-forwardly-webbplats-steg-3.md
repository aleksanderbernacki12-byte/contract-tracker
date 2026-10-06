# Forwardly website v2, step 3: Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add `/security`, `/privacy` and `/about` as drafts the owner reviews, so no header or footer link 404s. Then record what the owner must confirm before launch.

**Architecture:**
- One Server Component, `TextPage`, renders a calm text page:
  - eyebrow, heading and intro
  - an optional "Draft" badge
  - sections with a heading on the left and the body on the right, as in "Where it stops" on the service pages
- `Placeholder` marks facts the owner has not supplied yet, such as the contact address or the controller's name. It shows them highlighted in square brackets.
- Footer links move into `services.ts` next to the other navigation data.
- The existing Vitest guard is extended to every header and footer link.

**Tech Stack:**
- Next.js 16.3 (App Router), React 19.2, Tailwind CSS 4
- Vitest
- Playwright MCP

**Spec:** `docs/superpowers/specs/2026-10-06-forwardly-webbplats-design.md`. See the sections "Ordning" (steg 3) and "Textregler".

**Owner decisions (2026-10-06):**
- About describes the company only. No personal name.
- There is no registered company yet. The controller is shown as a placeholder.
- Documents are deleted 30 days after the reply.
- The contact address is a placeholder until a domain exists.

**Conventions for every task:**
- **Where to run commands:** web commands run from `~/contract-tracker/web`. Git commands run from `~/contract-tracker`.
- **Branch:** work on `website-v2-step-3`. Create it from `main` in Task 1.
- **After every code change:**
  - `pnpm exec tsc --noEmit` must print nothing.
  - `pnpm lint` must print nothing after `$ eslint`.
- **Before editing:** when unsure about a Next API, read `web/node_modules/next/dist/docs/` first.
- **Language:** all site copy is in English, exactly as written in this plan. Code identifiers are descriptive with no abbreviations. No comments unless the *why* is non-obvious.
- **Copy rules:**
  - Security and Privacy state only what is true today, or what the owner decided above.
  - Do not reword any copy. If something looks wrong, report it instead.
- **Commits:**
  - The message explains *why*.
  - End every message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  - Stage files by name, never `git add -A`, and never stage `web/AGENTS.md`.
- **Dev server:** `pnpm dev --port 3000`, started in the background. Check whether it is already running first, with `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/`.

**Where the facts come from:**
- **Anthropic API terms**, checked 2026-10-06 at https://privacy.claude.com/en/articles/7996868-is-my-data-used-for-model-training and https://platform.claude.com/docs/en/manage-claude/api-and-data-retention:
  - Anthropic does not train on API inputs and outputs by default.
  - It deletes them within 30 days.
  - Content flagged under its usage policy is the exception.
- **Caveat the owner must resolve before launch:** the invoice tools and the CLI run through Claude Code on a subscription, where consumer terms apply (`src/contract_tracker/extraction.py:87-97`, `invoices/*_extraction.py`). Only the mailbot's `extractor = "api"` path uses the API. Task 5 records this in the spec.

---

## File structure

| File | Responsibility |
|---|---|
| `web/src/components/text-page.tsx` | `TextPage` layout and the `Placeholder` mark |
| `web/src/app/security/page.tsx` | Security draft |
| `web/src/app/privacy/page.tsx` | Privacy draft |
| `web/src/app/about/page.tsx` | About |
| `web/src/components/services.ts` | Gains `FOOTER_LINKS` (modified) |
| `web/src/components/site-footer.tsx` | Reads `FOOTER_LINKS` (modified) |
| `web/src/components/services.test.ts` | Guard covers header and footer links (modified) |
| `docs/superpowers/specs/2026-10-06-forwardly-webbplats-design.md` | Gains the pre-launch confirmation list (modified) |

---

### Task 1: The shared text page layout

**Files:**
- Create: `web/src/components/text-page.tsx`

- [ ] **Step 1: Create the branch**

Run from `~/contract-tracker`:
```bash
git switch -c website-v2-step-3
```

- [ ] **Step 2: Create the component**

`web/src/components/text-page.tsx`:
```tsx
import type { ReactNode } from "react";

export type TextSection = { heading: string; body: ReactNode };

type TextPageProps = {
  eyebrow: string;
  title: ReactNode;
  intro: string;
  draft?: boolean;
  sections: readonly TextSection[];
};

export function Placeholder({ children }: { children: string }) {
  return <mark className="rounded bg-highlight/50 px-1 text-ink">[{children}]</mark>;
}

export function TextPage({ eyebrow, title, intro, draft = false, sections }: TextPageProps) {
  return (
    <>
      <section className="page-container py-20 md:py-28">
        <p className="font-mono text-[12px] uppercase tracking-[0.12em] text-ink-soft">{eyebrow}</p>
        <h1 className="mt-4 max-w-[14em] text-[clamp(40px,5.4vw,72px)] leading-[1.02]">{title}</h1>
        <p className="mt-6 max-w-[34em] text-lg text-ink-soft">{intro}</p>
        {draft && (
          <p className="mt-6 inline-block rounded-md bg-highlight/40 px-2.5 py-1 font-mono text-[11px] uppercase tracking-[0.12em] text-ink">
            Draft · to be confirmed before launch
          </p>
        )}
      </section>

      {sections.map((section) => (
        <section key={section.heading} className="border-t border-line">
          <div className="page-container grid gap-4 py-12 md:grid-cols-[0.8fr_1.2fr] md:gap-16 md:py-16">
            <h2 className="text-[clamp(24px,2.4vw,32px)] leading-[1.15]">{section.heading}</h2>
            <div className="max-w-[36em] text-[16px] text-ink-soft">{section.body}</div>
          </div>
        </section>
      ))}
    </>
  );
}
```

- [ ] **Step 3: Type-check and lint**

Run: `pnpm exec tsc --noEmit && pnpm lint`
Expected: clean.

- [ ] **Step 4: Commit**

```bash
git add web/src/components/text-page.tsx
git commit -m "$(cat <<'EOF'
Add a plain text page layout with visible placeholders

Security, Privacy and About are drafts; facts the owner has not supplied
yet must stand out on the page so they cannot ship by accident.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 2: The Security page

**Files:**
- Create: `web/src/app/security/page.tsx`

- [ ] **Step 1: Create the page**

`web/src/app/security/page.tsx`:
```tsx
import type { Metadata } from "next";
import { Placeholder, TextPage } from "@/components/text-page";

export const metadata: Metadata = {
  title: "Security — Forwardly",
  description: "Who reads the documents you send Forwardly, how long we keep them, and what we do not have yet.",
};

export default function SecurityPage() {
  return (
    <TextPage
      eyebrow="Security"
      title={
        <>
          How we handle <em className="text-seal">your documents.</em>
        </>
      }
      intro="You send us contracts and invoices, so you should know exactly where they go. This page lists only what is true today."
      draft
      sections={[
        {
          heading: "Who reads them",
          body: (
            <p>
              Your documents are read by our AI provider, Anthropic, through its commercial API. Under Anthropic’s
              commercial terms, it does not use them to train its models, and it deletes them within 30 days unless they
              are flagged under its usage policy.
            </p>
          ),
        },
        {
          heading: "A person checks every answer",
          body: (
            <p>
              Software recomputes every date and amount from the sentence it came from. A person then reviews each
              answer before it is sent to you. Nothing reaches you automatically during the pilot.
            </p>
          ),
        },
        {
          heading: "How long we keep them",
          body: (
            <p>
              We delete your documents and our working copies 30 days after we reply. Ask us and we delete them
              sooner.
            </p>
          ),
        },
        {
          heading: "What we never do",
          body: <p>We do not sell your documents, and we do not use them for anything except your check.</p>,
        },
        {
          heading: "What we do not have yet",
          body: (
            <p>
              We have no security certifications, and documents arrive by ordinary email. If your documents need more
              than that, tell us before you send them.
            </p>
          ),
        },
        {
          heading: "Questions",
          body: (
            <p>
              Write to <Placeholder>contact address</Placeholder>.
            </p>
          ),
        },
      ]}
    />
  );
}
```

- [ ] **Step 2: Type-check, lint and load the page**

Run: `pnpm exec tsc --noEmit && pnpm lint`. It must be clean.
Then run `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/security`.
Expected: `200`.

- [ ] **Step 3: Commit**

```bash
git add web/src/app/security/page.tsx
git commit -m "$(cat <<'EOF'
Say plainly where customer documents go and what we lack

Buyers sending contracts to an unknown pilot need the real answer, so the
page names the AI provider, the 30-day deletion and the missing
certifications instead of borrowing security language we cannot back.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 3: The Privacy page

**Files:**
- Create: `web/src/app/privacy/page.tsx`

- [ ] **Step 1: Create the page**

`web/src/app/privacy/page.tsx`:
```tsx
import type { Metadata } from "next";
import { Placeholder, TextPage } from "@/components/text-page";

export const metadata: Metadata = {
  title: "Privacy — Forwardly",
  description: "What Forwardly collects during the pilot, why, who else handles it and how to have it removed.",
};

export default function PrivacyPage() {
  return (
    <TextPage
      eyebrow="Privacy"
      title={
        <>
          Your data, <em className="text-seal">briefly.</em>
        </>
      }
      intro="What we collect, why we collect it, and how to have it removed."
      draft
      sections={[
        {
          heading: "Who is responsible",
          body: (
            <p>
              Forwardly is not yet a registered company. During the pilot, the person responsible for your data is{" "}
              <Placeholder>name and address</Placeholder>.
            </p>
          ),
        },
        {
          heading: "What we collect",
          body: (
            <p>
              Your work email and company name when you request a free check. The documents you send us, and the
              emails they arrive in.
            </p>
          ),
        },
        {
          heading: "Why",
          body: <p>Only to reply to your request and to run the check you asked for.</p>,
        },
        {
          heading: "Who else handles it",
          body: (
            <p>
              Anthropic reads your documents to find dates and prices. Our email provider,{" "}
              <Placeholder>email provider</Placeholder>, stores the emails you send us.
            </p>
          ),
        },
        {
          heading: "How long we keep it",
          body: (
            <p>
              Documents are deleted 30 days after we reply. Your request is kept until the pilot ends, unless you ask
              us to delete it sooner.
            </p>
          ),
        },
        {
          heading: "Your rights",
          body: (
            <p>
              You can ask to see, correct or delete your data by writing to <Placeholder>contact address</Placeholder>.
              You can also complain to the Swedish Authority for Privacy Protection (IMY).
            </p>
          ),
        },
        {
          heading: "Cookies",
          body: <p>This site sets no cookies and uses no analytics.</p>,
        },
      ]}
    />
  );
}
```

- [ ] **Step 2: Type-check, lint and load the page**

Run: `pnpm exec tsc --noEmit && pnpm lint`. It must be clean.
Then run `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/privacy`.
Expected: `200`.

- [ ] **Step 3: Commit**

```bash
git add web/src/app/privacy/page.tsx
git commit -m "$(cat <<'EOF'
Draft a short privacy page with the owner's open facts marked

The pilot collects work emails and real documents, so visitors need to
know who holds them and for how long; facts we do not have yet are
marked rather than invented.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 4: The About page

**Files:**
- Create: `web/src/app/about/page.tsx`

- [ ] **Step 1: Create the page**

`web/src/app/about/page.tsx`:
```tsx
import type { Metadata } from "next";
import Link from "next/link";
import { TextPage } from "@/components/text-page";

export const metadata: Metadata = {
  title: "About — Forwardly",
  description: "Forwardly reads the contracts and invoices a business already has and finds what they mean for its money.",
};

export default function AboutPage() {
  return (
    <TextPage
      eyebrow="About"
      title={
        <>
          The money <em className="text-seal">in your contracts.</em>
        </>
      }
      intro="Forwardly is a small, independent product built in Sweden. It reads the contracts and invoices a business already has and finds what they mean for its money: deadlines, overcharges and, soon, revenue left on the table."
      sections={[
        {
          heading: "Who it is for",
          body: (
            <p>
              Finance, legal and operations teams at companies of roughly 20 to 200 people, with more contracts than
              time to read them.
            </p>
          ),
        },
        {
          heading: "How we work",
          body: (
            <p>
              AI proposes. Software verifies. A person approves. Every figure is tied to the sentence it came from, and
              an unclear document goes to a person instead of a guess.
            </p>
          ),
        },
        {
          heading: "Where we are",
          body: (
            <>
              <p>
                We are testing Forwardly with a small number of companies in a free pilot. Forwardly is a working name.
              </p>
              <Link
                href="/free-check"
                className="mt-6 inline-block rounded-lg bg-ink px-5 py-3 text-[14.5px] font-medium text-paper hover:bg-ink/85"
              >
                Request a free check
              </Link>
            </>
          ),
        },
      ]}
    />
  );
}
```

- [ ] **Step 2: Type-check, lint and load the page**

Run: `pnpm exec tsc --noEmit && pnpm lint`. It must be clean.
Then run `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/about`.
Expected: `200`.

- [ ] **Step 3: Commit**

```bash
git add web/src/app/about/page.tsx
git commit -m "$(cat <<'EOF'
Describe Forwardly on an About page without a personal name

The owner chose to present the product rather than the person; the page
says who it is for, how it works and that it is still a pilot.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```

---

### Task 5: Guard every link, record the launch checklist, verify

**Files:**
- Modify: `web/src/components/services.ts`
- Modify: `web/src/components/site-footer.tsx`
- Modify: `web/src/components/services.test.ts`
- Modify: `docs/superpowers/specs/2026-10-06-forwardly-webbplats-design.md`

- [ ] **Step 1: Move the footer links next to the other navigation data**

Append to `web/src/components/services.ts`:
```ts

export const FOOTER_LINKS = [
  { label: "Security", href: "/security" },
  { label: "Privacy", href: "/privacy" },
  { label: "About", href: "/about" },
] as const;
```
In `web/src/components/site-footer.tsx`:
- Delete the local `footerLinks` constant.
- Add `import { FOOTER_LINKS } from "@/components/services";` below the `next/link` import.
- Replace `footerLinks.map` with `FOOTER_LINKS.map`.

- [ ] **Step 2: Extend the guard to header and footer links**

Replace `web/src/components/services.test.ts` with:
```ts
import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { FOOTER_LINKS, PRIMARY_LINKS, SERVICES } from "./services";

const appDirectory = fileURLToPath(new URL("../app", import.meta.url));

function missingPages(hrefs: readonly string[]): string[] {
  return hrefs.filter((href) => !existsSync(`${appDirectory}${href}/page.tsx`));
}

describe("site navigation", () => {
  it("links only to service pages that exist", () => {
    const serviceHrefs = SERVICES.flatMap((service) => (service.href === null ? [] : [service.href]));
    expect(missingPages(serviceHrefs)).toEqual([]);
  });

  it("links only to header and footer pages that exist", () => {
    const linkHrefs = [...PRIMARY_LINKS, ...FOOTER_LINKS].map((link) => link.href);
    expect(missingPages(linkHrefs)).toEqual([]);
  });
});
```

- [ ] **Step 3: Check that the new guard can fail, then that it passes**

Run from `~/contract-tracker`:
```bash
mv web/src/app/privacy web/src/app/privacy-moved
(cd web && pnpm test)
mv web/src/app/privacy-moved web/src/app/privacy
(cd web && pnpm test)
```
Expected:
- **First run:** FAIL, with `["/privacy"]` missing.
- **Second run:** PASS, with 13 tests passed (11 timeline and 2 guard).

Then run `pnpm exec tsc --noEmit && pnpm lint` from `web/`. Both must be clean.

- [ ] **Step 4: Record the launch checklist in the spec**

In `docs/superpowers/specs/2026-10-06-forwardly-webbplats-design.md`, directly after the line that ends with `**ägaren bekräftar dem innan sajten publiceras**.`, insert:
```markdown
- **Att bekräfta innan publicering (utkasten från steg 3):**
  - **Alla kunddokument går via Anthropics API**, där de kommersiella villkoren gäller: ingen träning och radering inom 30 dagar. I dag kör fakturaverktygen och CLI:t via Claude Code på en prenumeration, där konsumentvillkoren gäller. Bara mejlbotens `extractor = "api"` använder API:t.
  - **Dokumenten raderas faktiskt 30 dagar efter svaret**, manuellt tills det är automatiserat.
  - **Platshållarna är ifyllda:** personuppgiftsansvarig med namn och adress, kontaktadress och e-postleverantör.
  - **Pilotanmälningar sparas tills piloten slutar.** Bekräfta eller ändra.
  - **"No cookies, no analytics" stämmer fortfarande** efter Vercel och Neon.
  - **Utkastmärkningen "Draft · to be confirmed before launch" är borttagen** från Security och Privacy.
```

- [ ] **Step 5: Check the pages in the browser**

With the Playwright MCP, check each page at 1280 × 900 and again at 390 × 844. The pages are:
- `/security`
- `/privacy`
- `/about`

Take a full-page screenshot of each into `.playwright-mcp/` and check:
- All sections are present, in the order of the plan.
- Security and Privacy show the "Draft · to be confirmed before launch" badge. About does not.
- Each placeholder appears highlighted in square brackets. Security has 1 and Privacy has 3.
- At 1280, headings and bodies sit in two columns. At 390, everything is one column with nothing clipped.
- `document.documentElement.scrollWidth` equals the viewport width.

Also check that every footer and header link loads with no 404:
```bash
for path in / /security /privacy /about /free-check /services/contract-deadlines /services/invoice-check /services/revenue-check; do curl -s -o /dev/null -w "%{http_code} $path\n" "http://localhost:3000$path"; done
```
Expected: `200` for all eight.

- [ ] **Step 6: Check the cookie claim**

The Privacy page says the site sets no cookies. Verify it on two paths:
- **Browser:** on `/`, `/free-check` and `/privacy`, `document.cookie` must be `""`.
- **Server:** run `curl -s -D - -o /dev/null http://localhost:3000/ | grep -i set-cookie || echo NO_COOKIES`. Expected: `NO_COOKIES`.

Then run `browser_console_messages` at level `error`. Expected: 0 errors.

- [ ] **Step 7: Production build**

Run from `web/`: `pnpm build`
Expected: the build succeeds and lists `/security`, `/privacy` and `/about` as static.

- [ ] **Step 8: Fix what failed, then re-run the affected checks**

For every failed check, fix the cause in the relevant file. Then run `pnpm exec tsc --noEmit && pnpm lint && pnpm test` and repeat only the failed checks. Do not change the copy. If the cookie check fails, report it instead: the copy would then be untrue.

- [ ] **Step 9: Commit**

```bash
git add web/src/components/services.ts web/src/components/site-footer.tsx web/src/components/services.test.ts docs/superpowers/specs/2026-10-06-forwardly-webbplats-design.md <any files changed in Step 8, by name>
git commit -m "$(cat <<'EOF'
Guard every header and footer link and list what must be true at launch

All navigation now points at real pages, and the spec records the facts
the owner has to confirm before the drafts can go public, above all that
customer documents go through the API rather than a subscription.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>
EOF
)"
```
