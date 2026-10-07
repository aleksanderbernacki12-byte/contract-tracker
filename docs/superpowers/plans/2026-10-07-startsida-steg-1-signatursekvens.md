# Home page redesign, step 1: signature sequence Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the 3D paper hero on `/` with a scroll-driven HTML/CSS sequence in which one real contract clause is highlighted and visibly becomes a notice deadline. Mobile and reduced motion are included.

**Architecture:**
- **Data:** all example facts (contract text, dates, labels) live in one module, `web/src/content/examples.ts`.
- **Choreography:** a pure function, `sequenceFrame(progress, layout)`, turns scroll progress into numbers. It is fully unit-tested.
- **DOM writer:** a thin `applyFrame` writes those numbers to elements found by `data-part`. It runs in `requestAnimationFrame` and never through React state, the same pattern as the old hero.
- **Wire:** the line from the clause to the calendar card is a pure geometry function plus a small DOM drawer.
- **Reduced motion:** a separate static component shows the same story.
- **Removed:** three.js and React Three Fiber.

**Tech Stack:**
- Next.js 16.3 (App Router, Turbopack), React 19.2, Tailwind CSS 4
- Vitest
- Playwright MCP, for visual checks

**Spec:** `docs/superpowers/specs/2026-10-07-startsida-dokumentsekvens-design.md`, sections "1. Hero och signatursekvens", "Arkitektur", "Test" and "Verifiering". The approved prototype is `.superpowers/brainstorm/21712-1791327617/content/signature-sequence-v3.html` (gitignored). Open it to compare the feel.

**Conventions for every task:**
- **Where to run commands:** web commands run from `~/contract-tracker/web`. Git commands run from `~/contract-tracker`.
- **Branch:** work on `home-signature-sequence`. Create it from `main` in Task 1.
- **After every code change:**
  - `pnpm exec tsc --noEmit` must print nothing.
  - `pnpm lint` must print nothing after `$ eslint`.
- **Before editing:** `web/AGENTS.md` says this Next.js version may differ from training data. When unsure about a Next API, read `web/node_modules/next/dist/docs/` first.
- **Language:** all site copy is in English, exactly as written in this plan. Code identifiers are descriptive with no abbreviations. No comments unless the *why* is non-obvious.
- **Copy rules:**
  - Promise only what is verified.
  - The example companies are made up.
  - Do not change the copy without asking.
- **Commits:**
  - The message explains *why*.
  - End every message with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
  - Stage files by name, never `git add -A`, and never stage `web/AGENTS.md`.
- **Dev server:** check whether it is already running with `curl -s -o /dev/null -w "%{http_code}" http://localhost:3000/`. If not, start `pnpm dev --port 3000` in the background.

**One deviation from the spec, on purpose:** the spec's "See an example" button links to `#example`, but the example report only arrives in step 3. Until then the button links to `/services/contract-deadlines`, which already shows an example reply. Step 3 changes it to `#example`.

**The example facts are checked against the real date engine:**
- `calendar_events` in `src/contract_tracker/date_engine.py`, for a 36-month term from 2026-01-01 with three months' notice and 12-month renewals, returns its first deadline on 2028-09-29.
- 2028-09-30 is a Saturday.

---

## File structure

| File | Status | Responsibility |
|---|---|---|
| `web/src/content/examples.ts` | create | The deadline example: contract clauses, key phrases, dates and display labels. |
| `web/src/content/examples.test.ts` | create | Recomputes the dates and labels, and checks that the quotes are verbatim. |
| `web/src/components/signature/sequence-steps.ts` | create | The four step captions. |
| `web/src/components/signature/sequence-timeline.ts` | create | Pure choreography: `sequenceFrame`, `timelineOffset`, layout breakpoint, back-sheet poses, timeline geometry. |
| `web/src/components/signature/sequence-timeline.test.ts` | create | Start and end states, caption windows, choreography order. |
| `web/src/components/signature/sequence-wire.ts` | create | Wire geometry (pure) and the DOM drawer shared by both modes. |
| `web/src/components/signature/sequence-wire.test.ts` | create | Wire paths for both layouts. |
| `web/src/components/signature/dom-parts.ts` | create | Finds elements by `data-part`. |
| `web/src/components/signature/hero-copy.tsx` | create | Heading, intro and the two buttons. |
| `web/src/components/signature/contract-sheet.tsx` | create | The contract with markable sentences and key phrases. |
| `web/src/components/signature/deadline-result.tsx` | create | The timeline and the calendar card. |
| `web/src/components/signature/wire-overlay.tsx` | create | The SVG for the wire. |
| `web/src/components/signature/static-sequence.tsx` | create | The reduced-motion version. |
| `web/src/components/signature/apply-frame.ts` | create | Writes one frame to the DOM. |
| `web/src/components/signature/signature-sequence.tsx` | create | Chooses the mode. Runs the track, the sticky stage and the scroll loop. |
| `web/src/app/globals.css` | modify | Adds the `sheet` colour token. |
| `web/src/app/page.tsx` | modify | Uses `SignatureSequence` instead of `HeroSection`. |
| `web/src/components/hero/` | delete | The old 3D hero (14 files). |
| `web/package.json`, `web/pnpm-lock.yaml` | modify | Removes `three`, `@react-three/fiber` and `@types/three`. |

---

### Task 1: Branch and example data

**Files:**
- Create: `web/src/content/examples.ts`
- Test: `web/src/content/examples.test.ts`

- [ ] **Step 1: Create the branch**

```bash
cd ~/contract-tracker && git checkout main && git checkout -b home-signature-sequence
```

Expected: `Switched to a new branch 'home-signature-sequence'`

- [ ] **Step 2: Write the failing test**

Create `web/src/content/examples.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { DEADLINE_EXAMPLE, keyPhrasesOf } from "./examples";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function utcDate(isoDay: string): Date {
  return new Date(`${isoDay}T00:00:00Z`);
}

function isoDayOf(date: Date): string {
  return date.toISOString().slice(0, 10);
}

function addMonths(isoDay: string, months: number): string {
  const date = utcDate(isoDay);
  const target = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + months, 1));
  const lastDayOfMonth = new Date(Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0)).getUTCDate();
  target.setUTCDate(Math.min(date.getUTCDate(), lastDayOfMonth));
  return isoDayOf(target);
}

function addDays(isoDay: string, days: number): string {
  const date = utcDate(isoDay);
  date.setUTCDate(date.getUTCDate() + days);
  return isoDayOf(date);
}

function previousWorkingDay(isoDay: string): string {
  let day = isoDay;
  while ([0, 6].includes(utcDate(day).getUTCDay())) {
    day = addDays(day, -1);
  }
  return day;
}

function formatDay(isoDay: string): string {
  const date = utcDate(isoDay);
  return `${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]} ${date.getUTCFullYear()}`;
}

describe("the deadline example", () => {
  const example = DEADLINE_EXAMPLE;

  it("ends the term the day before three years after the start", () => {
    expect(addDays(addMonths(example.termStart, example.termMonths), -1)).toBe(example.termEnd);
  });

  it("counts the notice period back from the end of the term onto a Saturday", () => {
    expect(addMonths(example.termEnd, -example.noticeMonths)).toBe(example.noticeDayBeforeAdjustment);
    expect(utcDate(example.noticeDayBeforeAdjustment).getUTCDay()).toBe(6);
  });

  it("moves the last day to the working day before", () => {
    expect(previousWorkingDay(example.noticeDayBeforeAdjustment)).toBe(example.lastDayToGiveNotice);
  });

  it("labels every date the way it is computed", () => {
    const lastDay = utcDate(example.lastDayToGiveNotice);
    expect(example.labels.termStart).toBe(formatDay(example.termStart));
    expect(example.labels.termEnd).toBe(formatDay(example.termEnd));
    expect(example.labels.lastDayToGiveNotice).toBe(
      `${WEEKDAYS[lastDay.getUTCDay()]} ${formatDay(example.lastDayToGiveNotice)}`,
    );
    expect(example.labels.calendarMonth).toBe(MONTHS[lastDay.getUTCMonth()].toUpperCase());
    expect(example.labels.calendarDay).toBe(String(lastDay.getUTCDate()));
    expect(example.labels.weekendNote.startsWith(`${formatDay(example.noticeDayBeforeAdjustment)} is a Saturday`)).toBe(
      true,
    );
  });

  it("quotes the source clause word for word", () => {
    const sourceClauses = example.clauses.filter((clause) => clause.isSource);
    expect(sourceClauses).toHaveLength(1);
    const [sourceClause] = sourceClauses;
    expect(example.source.reference).toBe(`§${sourceClause.reference}`);
    expect(sourceClause.sentences.map((sentence) => sentence.text)).toContain(example.source.quote);
  });

  it("takes each key phrase from inside its own sentence, term first", () => {
    for (const sentence of example.clauses.flatMap((clause) => clause.sentences)) {
      if (sentence.keyPhrase) {
        expect(sentence.text).toContain(sentence.keyPhrase);
      }
    }
    expect(keyPhrasesOf(example.clauses)).toEqual([
      "three years from 1 January 2026",
      "three months before the end of the term",
    ]);
  });
});
```

- [ ] **Step 3: Run the test to verify it fails**

Run: `cd ~/contract-tracker/web && pnpm exec vitest run src/content/examples.test.ts`
Expected: FAIL with `Failed to resolve import "./examples"`.

- [ ] **Step 4: Write the data**

Create `web/src/content/examples.ts`:

```ts
export type Sentence = { text: string; keyPhrase?: string };

export type ContractClause = {
  reference: string;
  heading?: string;
  sentences: readonly Sentence[];
  nested?: boolean;
  isSource?: boolean;
};

export type DeadlineExample = {
  title: string;
  subtitle: string;
  counterparty: string;
  clauses: readonly ContractClause[];
  termStart: string;
  termMonths: number;
  noticeMonths: number;
  termEnd: string;
  noticeDayBeforeAdjustment: string;
  lastDayToGiveNotice: string;
  labels: {
    termStart: string;
    termEnd: string;
    lastDayToGiveNotice: string;
    calendarMonth: string;
    calendarDay: string;
    weekendNote: string;
  };
  source: { reference: string; heading: string; quote: string };
};

const NOTICE_SENTENCE: Sentence = {
  text: "It renews for 12 months at a time unless terminated three months before the end of the term.",
  keyPhrase: "three months before the end of the term",
};

export const DEADLINE_EXAMPLE: DeadlineExample = {
  title: "Service Agreement",
  subtitle: "Northwind Facilities AB · signed Dec 2025 · page 2 of 5",
  counterparty: "Northwind",
  clauses: [
    {
      reference: "§3",
      heading: "Invoicing",
      sentences: [
        { text: "The Supplier invoices the monthly fee in advance." },
        { text: "Invoices are payable within 30 days." },
      ],
    },
    { reference: "§4", heading: "Term and termination", sentences: [] },
    {
      reference: "4.1",
      nested: true,
      sentences: [{ text: "The agreement enters into force when signed by both parties." }],
    },
    {
      reference: "4.2",
      nested: true,
      isSource: true,
      sentences: [
        {
          text: "The agreement runs for three years from 1 January 2026.",
          keyPhrase: "three years from 1 January 2026",
        },
        NOTICE_SENTENCE,
      ],
    },
    {
      reference: "4.3",
      nested: true,
      sentences: [
        { text: "Either party may terminate the agreement with immediate effect if the other party materially breaches it." },
      ],
    },
    {
      reference: "§5",
      heading: "Liability",
      sentences: [{ text: "Each party’s liability is limited to the fees paid in the twelve months before the claim." }],
    },
  ],
  termStart: "2026-01-01",
  termMonths: 36,
  noticeMonths: 3,
  termEnd: "2028-12-31",
  noticeDayBeforeAdjustment: "2028-09-30",
  lastDayToGiveNotice: "2028-09-29",
  labels: {
    termStart: "1 Jan 2026",
    termEnd: "31 Dec 2028",
    lastDayToGiveNotice: "Fri 29 Sep 2028",
    calendarMonth: "SEP",
    calendarDay: "29",
    weekendNote: "30 Sep 2028 is a Saturday, so the last day moves to Friday.",
  },
  source: { reference: "§4.2", heading: "Term and termination", quote: NOTICE_SENTENCE.text },
};

export function keyPhrasesOf(clauses: readonly ContractClause[]): string[] {
  return clauses.flatMap((clause) =>
    clause.sentences.flatMap((sentence) => (sentence.keyPhrase ? [sentence.keyPhrase] : [])),
  );
}
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `cd ~/contract-tracker/web && pnpm exec vitest run src/content/examples.test.ts`
Expected: PASS, 6 tests.

Then run `pnpm exec tsc --noEmit` and `pnpm lint`. Both must be clean.

- [ ] **Step 6: Commit**

```bash
cd ~/contract-tracker && git add web/src/content/examples.ts web/src/content/examples.test.ts && git commit -m "Keep the home page's example contract and its dates in one tested place

The sequence turns a clause into a date on screen, so the date must be the one
our engine would really send.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 2: Steps and choreography

**Files:**
- Create: `web/src/components/signature/sequence-steps.ts`
- Create: `web/src/components/signature/sequence-timeline.ts`
- Test: `web/src/components/signature/sequence-timeline.test.ts`

- [ ] **Step 1: Write the step captions**

Create `web/src/components/signature/sequence-steps.ts`:

```ts
export type SequenceStep = { lead: string; emphasis: string | null; text: string };

export const SEQUENCE_STEPS: readonly SequenceStep[] = [
  { lead: "A contract, as it is.", emphasis: null, text: "Forward it by email. No login, no new tool." },
  {
    lead: "We find the clause ",
    emphasis: "that matters.",
    text: "Quoted word for word. The early-termination clause is not the one.",
  },
  {
    lead: "Software works out ",
    emphasis: "the date.",
    text: "Three months back from the end of the term. Weekends move to the working day before.",
  },
  { lead: "You get ", emphasis: "the day to act.", text: "In your calendar, with the clause it came from." },
];
```

- [ ] **Step 2: Write the failing test**

Create `web/src/components/signature/sequence-timeline.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { CAPTION_WINDOWS, TIMELINE_RANGE, easeInOutCubic, layoutFor, sequenceFrame, timelineOffset } from "./sequence-timeline";

const samples = Array.from({ length: 1001 }, (_, index) => index / 1000);

describe("layout and easing", () => {
  it("switches to the wide layout at 900px", () => {
    expect(layoutFor(899)).toBe("narrow");
    expect(layoutFor(900)).toBe("wide");
  });

  it("eases in and out symmetrically", () => {
    expect(easeInOutCubic(0)).toBe(0);
    expect(easeInOutCubic(0.5)).toBeCloseTo(0.5);
    expect(easeInOutCubic(1)).toBe(1);
    expect(easeInOutCubic(0.25)).toBeLessThan(0.25);
  });
});

describe("sequenceFrame at the ends", () => {
  it("starts with the hero shown and the contract tilted to the right", () => {
    const frame = sequenceFrame(0, "wide");
    expect(frame.heroOpacity).toBe(1);
    expect(frame.documentPose).toEqual({ x: 0.2, y: 0.03, z: -70, rotateX: 24, rotateZ: -5, scale: 0.8 });
    expect(frame.captionOpacities).toEqual([0, 0, 0, 0]);
    expect(frame.highlights).toEqual([0, 0]);
    expect(frame.termFlight).toBe(0);
    expect(frame.card).toBe(0);
    expect(frame.wire).toBe(0);
  });

  it("ends with the contract on the left and the dated answer tied to its source", () => {
    const frame = sequenceFrame(1, "wide");
    expect(frame.heroOpacity).toBe(0);
    expect(frame.documentPose.x).toBeCloseTo(-0.23);
    expect(frame.documentPose.scale).toBeCloseTo(0.84);
    expect(frame.documentPose.rotateX).toBeCloseTo(0);
    expect(frame.highlights).toEqual([1, 1]);
    expect(frame.dim).toBe(1);
    expect(frame.captionOpacities).toEqual([0, 0, 0, 1]);
    expect(frame.card).toBe(1);
    expect(frame.wire).toBe(1);
  });

  it("stacks the narrow layout: centred, then moved up and shrunk", () => {
    const start = sequenceFrame(0, "narrow").documentPose;
    const end = sequenceFrame(1, "narrow").documentPose;
    expect(start.x).toBe(0);
    expect(start.y).toBeCloseTo(0.2);
    expect(start.scale).toBeCloseTo(0.66);
    expect(end.x).toBe(0);
    expect(end.y).toBeCloseTo(-0.17);
    expect(end.scale).toBeCloseTo(0.62);
  });
});

describe("captions", () => {
  it("has one window per step, back to back", () => {
    expect(CAPTION_WINDOWS).toHaveLength(4);
    CAPTION_WINDOWS.slice(1).forEach(([start], index) => expect(start).toBe(CAPTION_WINDOWS[index][1]));
  });

  it("never shows more than one caption in total", () => {
    for (const progress of samples) {
      const total = sequenceFrame(progress, "wide").captionOpacities.reduce((sum, value) => sum + value, 0);
      expect(total).toBeLessThanOrEqual(1 + 1e-9);
    }
  });

  it("marks the step whose caption is showing", () => {
    expect(sequenceFrame(0, "wide").activeStep).toBe(0);
    expect(sequenceFrame(0.2, "wide").activeStep).toBe(0);
    expect(sequenceFrame(0.4, "wide").activeStep).toBe(1);
    expect(sequenceFrame(0.6, "wide").activeStep).toBe(2);
    expect(sequenceFrame(0.9, "wide").activeStep).toBe(3);
    expect(sequenceFrame(1, "wide").activeStep).toBe(3);
  });
});

describe("choreography order", () => {
  it("highlights the term sentence before the notice sentence", () => {
    const frame = sequenceFrame(0.355, "wide");
    expect(frame.highlights[0]).toBeGreaterThan(frame.highlights[1]);
    expect(sequenceFrame(0.36, "wide").highlights[0]).toBeCloseTo(1);
  });

  it("lands the term phrase before the axis finishes and the notice phrase as the bar appears", () => {
    expect(sequenceFrame(0.61, "wide").termFlight).toBeCloseTo(1);
    expect(sequenceFrame(0.61, "wide").axis).toBeLessThan(1);
    expect(sequenceFrame(0.735, "wide").noticeFlight).toBeCloseTo(1);
    expect(sequenceFrame(0.74, "wide").noticeBar).toBeGreaterThan(0);
  });

  it("draws the wire only once the calendar card is nearly in place", () => {
    for (const progress of samples) {
      const frame = sequenceFrame(progress, "wide");
      if (frame.wire > 0) {
        expect(frame.card).toBeGreaterThan(0.9);
      }
    }
  });
});

describe("timelineOffset", () => {
  it("maps the ends of the range to 0 and 1", () => {
    expect(timelineOffset(TIMELINE_RANGE.start)).toBe(0);
    expect(timelineOffset(TIMELINE_RANGE.end)).toBe(1);
  });

  it("puts the last day to give notice just before the end of the term", () => {
    const lastDay = timelineOffset("2028-09-29");
    const termEnd = timelineOffset("2028-12-31");
    expect(lastDay).toBeGreaterThan(0.8);
    expect(termEnd).toBeGreaterThan(lastDay);
    expect(termEnd).toBeLessThan(1);
  });
});
```

- [ ] **Step 3: Run the test to verify it fails**

Run: `cd ~/contract-tracker/web && pnpm exec vitest run src/components/signature/sequence-timeline.test.ts`
Expected: FAIL with `Failed to resolve import "./sequence-timeline"`.

- [ ] **Step 4: Write the choreography**

Create `web/src/components/signature/sequence-timeline.ts`. The windows are the ones in the spec's "Koreografi" table.

```ts
export type SequenceLayout = "wide" | "narrow";

type TimeWindow = readonly [start: number, end: number];

export type DocumentPose = { x: number; y: number; z: number; rotateX: number; rotateZ: number; scale: number };

export type SequenceFrame = {
  heroOpacity: number;
  heroLift: number;
  // x is a fraction of the stage width and y of the stage height, so the frame stays independent of screen size.
  documentPose: DocumentPose;
  documentLift: number;
  backSheetsSpread: number;
  backSheetsOpacity: number;
  captionOpacities: number[];
  activeStep: number;
  highlights: [number, number];
  dim: number;
  sourceBadge: number;
  termFlight: number;
  noticeFlight: number;
  axis: number;
  startMark: number;
  endMark: number;
  noticeBar: number;
  pin: number;
  pinLabel: number;
  weekendNote: number;
  card: number;
  wire: number;
};

export const SMOOTHING = 0.12;
export const SETTLE_THRESHOLD = 0.0004;
export const WIDE_BREAKPOINT = 900;

const CAPTION_FADE = 0.025;
export const CAPTION_WINDOWS: readonly TimeWindow[] = [
  [0.1, 0.27],
  [0.27, 0.47],
  [0.47, 0.78],
  [0.78, 1.2],
];

export const TIMELINE_RANGE = { start: "2025-12-01", end: "2029-03-31" } as const;
export const TIMELINE_YEARS = [2026, 2027, 2028, 2029] as const;
export const TIMELINE_GEOMETRY = { height: 120, axisTop: 56, barTop: 50, barHeight: 14 } as const;

export const BACK_SHEETS = [
  { title: "Invoice 4471", depth: -30, rotate: -7, x: -40, y: 18, spreadRotate: -5, spreadX: -70, spreadY: 30 },
  { title: "Customer Agreement", depth: -15, rotate: 5, x: 36, y: -10, spreadRotate: 5, spreadX: 70, spreadY: 20 },
] as const;

export function layoutFor(viewportWidth: number): SequenceLayout {
  return viewportWidth >= WIDE_BREAKPOINT ? "wide" : "narrow";
}

export function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value));
}

export function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

export function lerp(from: number, to: number, t: number): number {
  return from + (to - from) * t;
}

function progressIn(progress: number, [start, end]: TimeWindow): number {
  return clamp01((progress - start) / (end - start));
}

function eased(progress: number, window: TimeWindow): number {
  return easeInOutCubic(progressIn(progress, window));
}

export function timelineOffset(isoDay: string): number {
  const start = Date.parse(TIMELINE_RANGE.start);
  return (Date.parse(isoDay) - start) / (Date.parse(TIMELINE_RANGE.end) - start);
}

export function backSheetTransform(sheet: (typeof BACK_SHEETS)[number], spread: number): string {
  return (
    `translateZ(${sheet.depth}px) rotate(${sheet.rotate + sheet.spreadRotate * spread}deg) ` +
    `translate(${sheet.x + sheet.spreadX * spread}px, ${sheet.y + sheet.spreadY * spread}px)`
  );
}

function documentPose(focus: number, slide: number, layout: SequenceLayout): DocumentPose {
  const tilt = { z: lerp(-70, 0, focus), rotateX: lerp(24, 0, focus), rotateZ: lerp(-5, 0, focus) };
  if (layout === "wide") {
    return {
      x: lerp(lerp(0.2, 0, focus), -0.23, slide),
      y: lerp(0.03, 0, focus),
      ...tilt,
      scale: lerp(lerp(0.8, 1, focus), 0.84, slide),
    };
  }
  return {
    x: 0,
    y: lerp(lerp(0.2, 0.04, focus), -0.17, slide),
    ...tilt,
    scale: lerp(lerp(0.66, 0.86, focus), 0.62, slide),
  };
}

export function sequenceFrame(progress: number, layout: SequenceLayout): SequenceFrame {
  const focus = eased(progress, [0.04, 0.24]);
  const slide = eased(progress, [0.47, 0.58]);
  const heroOut = eased(progress, [0.015, 0.09]);
  const captionOpacities = CAPTION_WINDOWS.map(([start, end]) =>
    Math.min(progressIn(progress, [start - CAPTION_FADE, start]), 1 - progressIn(progress, [end - CAPTION_FADE, end])),
  );
  const activeStep = CAPTION_WINDOWS.findIndex(
    ([start, end]) => progress >= start - CAPTION_FADE && progress < end - CAPTION_FADE,
  );

  return {
    heroOpacity: 1 - heroOut,
    heroLift: heroOut,
    documentPose: documentPose(focus, slide, layout),
    documentLift: focus * (1 - 0.6 * slide),
    backSheetsSpread: eased(progress, [0.08, 0.3]),
    backSheetsOpacity: 1 - progressIn(progress, [0.16, 0.3]),
    captionOpacities,
    activeStep: Math.max(0, activeStep),
    highlights: [eased(progress, [0.29, 0.36]), eased(progress, [0.35, 0.45])],
    dim: progressIn(progress, [0.3, 0.42]),
    sourceBadge: progressIn(progress, [0.3, 0.34]),
    termFlight: eased(progress, [0.52, 0.61]),
    noticeFlight: eased(progress, [0.64, 0.735]),
    axis: eased(progress, [0.6, 0.67]),
    startMark: progressIn(progress, [0.61, 0.64]),
    endMark: progressIn(progress, [0.64, 0.67]),
    noticeBar: eased(progress, [0.73, 0.76]),
    pin: eased(progress, [0.75, 0.8]),
    pinLabel: progressIn(progress, [0.78, 0.81]),
    weekendNote: progressIn(progress, [0.79, 0.83]),
    card: eased(progress, [0.81, 0.89]),
    wire: eased(progress, [0.87, 0.96]),
  };
}
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `cd ~/contract-tracker/web && pnpm exec vitest run src/components/signature/sequence-timeline.test.ts`
Expected: PASS, 13 tests.

Then run `pnpm exec tsc --noEmit` and `pnpm lint`. Both must be clean.

- [ ] **Step 6: Commit**

```bash
cd ~/contract-tracker && git add web/src/components/signature/sequence-steps.ts web/src/components/signature/sequence-timeline.ts web/src/components/signature/sequence-timeline.test.ts && git commit -m "Describe the signature sequence as pure timing, so its order can be tested

The story only works if the clause is marked before it becomes a date, and the
line to the source appears last.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 3: The wire between source and result

**Files:**
- Create: `web/src/components/signature/dom-parts.ts`
- Create: `web/src/components/signature/sequence-wire.ts`
- Test: `web/src/components/signature/sequence-wire.test.ts`

- [ ] **Step 1: Write the failing test**

Create `web/src/components/signature/sequence-wire.test.ts`:

```ts
import { describe, expect, it } from "vitest";
import { wireGeometry } from "./sequence-wire";

const phrase = { left: 200, top: 300, width: 150, height: 20 };
const quote = { left: 700, top: 500, width: 300, height: 40 };

describe("wireGeometry", () => {
  it("runs sideways from the end of the phrase to the quote on wide screens", () => {
    expect(wireGeometry(phrase, quote, "wide")).toEqual({
      start: { x: 350, y: 310 },
      end: { x: 694, y: 512 },
      path: "M350,310 C440,310 604,512 694,512",
    });
  });

  it("runs down the left margin on narrow screens so it never crosses the timeline labels", () => {
    expect(wireGeometry(phrase, quote, "narrow")).toEqual({
      start: { x: 200, y: 316 },
      end: { x: 694, y: 512 },
      path: "M200,316 C6,356 6,472 694,512",
    });
  });
});
```

- [ ] **Step 2: Run the test to verify it fails**

Run: `cd ~/contract-tracker/web && pnpm exec vitest run src/components/signature/sequence-wire.test.ts`
Expected: FAIL with `Failed to resolve import "./sequence-wire"`.

- [ ] **Step 3: Write the part lookup**

Create `web/src/components/signature/dom-parts.ts`:

```ts
export function requirePart<ElementType extends Element = HTMLElement>(root: ParentNode, name: string): ElementType {
  const element = root.querySelector<ElementType>(`[data-part="${name}"]`);
  if (!element) {
    throw new Error(`Missing element with data-part="${name}"`);
  }
  return element;
}

export function requireParts<ElementType extends Element = HTMLElement>(root: ParentNode, name: string): ElementType[] {
  const elements = [...root.querySelectorAll<ElementType>(`[data-part="${name}"]`)];
  if (elements.length === 0) {
    throw new Error(`Missing elements with data-part="${name}"`);
  }
  return elements;
}
```

- [ ] **Step 4: Write the wire**

Create `web/src/components/signature/sequence-wire.ts`:

```ts
import { requirePart, requireParts } from "./dom-parts";
import type { SequenceLayout } from "./sequence-timeline";

export type Box = { left: number; top: number; width: number; height: number };
export type Point = { x: number; y: number };
export type WireGeometry = { start: Point; end: Point; path: string };
export type WireParts = {
  path: SVGPathElement;
  start: SVGCircleElement;
  end: SVGCircleElement;
  phrase: HTMLElement;
  quote: HTMLElement;
};

const WIDE_CURVE = 90;
const NARROW_MARGIN = 6;
const NARROW_DROP = 40;
const QUOTE_GAP = 6;
const QUOTE_FIRST_LINE = 12;
const PHRASE_BASELINE_INSET = 4;

export function wireGeometry(phrase: Box, quote: Box, layout: SequenceLayout): WireGeometry {
  const end = { x: quote.left - QUOTE_GAP, y: quote.top + QUOTE_FIRST_LINE };
  if (layout === "wide") {
    const start = { x: phrase.left + phrase.width, y: phrase.top + phrase.height / 2 };
    return {
      start,
      end,
      path: `M${start.x},${start.y} C${start.x + WIDE_CURVE},${start.y} ${end.x - WIDE_CURVE},${end.y} ${end.x},${end.y}`,
    };
  }
  const start = { x: phrase.left, y: phrase.top + phrase.height - PHRASE_BASELINE_INSET };
  return {
    start,
    end,
    path:
      `M${start.x},${start.y} C${NARROW_MARGIN},${start.y + NARROW_DROP} ` +
      `${NARROW_MARGIN},${end.y - NARROW_DROP} ${end.x},${end.y}`,
  };
}

export function relativeBox(element: Element, origin: DOMRect): Box {
  const rect = element.getBoundingClientRect();
  return { left: rect.left - origin.left, top: rect.top - origin.top, width: rect.width, height: rect.height };
}

export function collectWireParts(root: HTMLElement): WireParts {
  const [, noticePhrase] = requireParts<HTMLElement>(root, "key-phrase");
  return {
    path: requirePart<SVGPathElement>(root, "wire-path"),
    start: requirePart<SVGCircleElement>(root, "wire-start"),
    end: requirePart<SVGCircleElement>(root, "wire-end"),
    phrase: noticePhrase,
    quote: requirePart<HTMLElement>(root, "source-quote"),
  };
}

export function drawWire(root: HTMLElement, parts: WireParts, layout: SequenceLayout, drawn: number): void {
  const origin = root.getBoundingClientRect();
  const geometry = wireGeometry(relativeBox(parts.phrase, origin), relativeBox(parts.quote, origin), layout);
  parts.path.setAttribute("d", geometry.path);
  parts.path.style.strokeDashoffset = String(1 - drawn);
  parts.start.setAttribute("cx", String(geometry.start.x));
  parts.start.setAttribute("cy", String(geometry.start.y));
  parts.end.setAttribute("cx", String(geometry.end.x));
  parts.end.setAttribute("cy", String(geometry.end.y));
  parts.start.style.opacity = drawn > 0 ? "1" : "0";
  parts.end.style.opacity = drawn >= 1 ? "1" : "0";
}
```

- [ ] **Step 5: Run the test to verify it passes**

Run: `cd ~/contract-tracker/web && pnpm exec vitest run src/components/signature/sequence-wire.test.ts`
Expected: PASS, 2 tests.

Then run `pnpm exec tsc --noEmit` and `pnpm lint`. Both must be clean.

- [ ] **Step 6: Commit**

```bash
cd ~/contract-tracker && git add web/src/components/signature/dom-parts.ts web/src/components/signature/sequence-wire.ts web/src/components/signature/sequence-wire.test.ts && git commit -m "Draw the line that ties a deadline back to the sentence it came from

The visible link from source to result is the reason to trust the date, so its
route is computed and tested rather than eyeballed.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 4: The pieces on stage

**Files:**
- Modify: `web/src/app/globals.css` (the `@theme` block)
- Create: `web/src/components/signature/hero-copy.tsx`
- Create: `web/src/components/signature/contract-sheet.tsx`
- Create: `web/src/components/signature/deadline-result.tsx`
- Create: `web/src/components/signature/wire-overlay.tsx`

All four components take no client hooks. They get a `settled` flag. `settled={true}` renders the final state, used for reduced motion. `settled={false}` renders the hidden starting state, which `applyFrame` then animates. Every element that moves has a `data-part`.

- [ ] **Step 1: Add the sheet colour**

In `web/src/app/globals.css`, add one line to the first `@theme` block, after `--color-card: #fffdf8;`:

```css
  --color-sheet: #fbfaf6;
```

- [ ] **Step 2: Write the hero copy**

Create `web/src/components/signature/hero-copy.tsx`:

```tsx
import Link from "next/link";

export function HeroCopy() {
  return (
    <>
      <h1 id="hero-title" className="text-[40px] leading-[0.98] min-[900px]:text-[clamp(46px,5.4vw,78px)]">
        Know what you owe. <em className="text-seal">And when to act.</em>
      </h1>
      <p className="mt-3 max-w-[26em] text-base text-ink-soft min-[900px]:mt-[22px] min-[900px]:text-lg">
        We check contract deadlines and invoice prices against what you signed, with the source clause attached.
      </p>
      <div className="mt-[18px] flex flex-wrap gap-3 min-[900px]:mt-[30px]">
        <Link
          href="/free-check"
          className="rounded-lg bg-ink px-5 py-3 text-[15px] font-medium text-paper hover:bg-ink/85"
        >
          Request a free check
        </Link>
        <Link
          href="/services/contract-deadlines"
          className="rounded-lg px-5 py-3 text-[15px] font-medium text-ink shadow-[inset_0_0_0_1px_rgba(23,25,30,0.25)] hover:bg-ink/5"
        >
          See an example
        </Link>
      </div>
    </>
  );
}
```

- [ ] **Step 3: Write the contract sheet**

Create `web/src/components/signature/contract-sheet.tsx`:

```tsx
import { Fragment } from "react";
import { DEADLINE_EXAMPLE, type ContractClause, type Sentence } from "@/content/examples";
import { BACK_SHEETS, backSheetTransform } from "./sequence-timeline";

const HIGHLIGHT_IMAGE = "linear-gradient(rgba(242, 201, 76, 0.8), rgba(242, 201, 76, 0.8))";
const DIMMED_OPACITY = 0.32;
const CLAUSE_NUMBER_CLASS = "absolute -left-[46px] top-0.5 font-mono text-[11.5px] font-medium text-ink-faint";

export function ContractSheet({ settled }: { settled: boolean }) {
  return (
    <div className="relative [transform-style:preserve-3d]">
      {!settled &&
        BACK_SHEETS.map((sheet) => (
          <div
            key={sheet.title}
            data-part="back-sheet"
            aria-hidden="true"
            className="absolute inset-0 rounded-[3px] bg-sheet shadow-[0_30px_50px_-28px_rgba(0,0,0,0.3)]"
            style={{ transform: backSheetTransform(sheet, 0) }}
          >
            <span className="absolute left-[30px] top-[26px] font-serif text-lg text-[#8a8c88]">{sheet.title}</span>
          </div>
        ))}
      <article
        data-part="sheet"
        aria-label="Example contract"
        className="relative rounded-[3px] bg-sheet pb-9 pl-[74px] pr-10 pt-[34px] shadow-[0_24px_40px_-36px_rgba(23,25,30,0.3),0_0_0_1px_rgba(23,25,30,0.05)]"
      >
        <p className="font-serif text-[25px] tracking-[-0.01em]">{DEADLINE_EXAMPLE.title}</p>
        <p className="mb-[18px] mt-0.5 text-[11px] text-ink-faint">{DEADLINE_EXAMPLE.subtitle}</p>
        {DEADLINE_EXAMPLE.clauses.map((clause) => (
          <Clause key={clause.reference} clause={clause} settled={settled} />
        ))}
      </article>
    </div>
  );
}

function Clause({ clause, settled }: { clause: ContractClause; settled: boolean }) {
  return (
    <div
      data-part={clause.isSource ? undefined : "dimmed"}
      className={`relative font-serif text-[15px] leading-[1.62] text-[#2b2e33] ${clause.nested ? "mt-1.5" : "mt-3"}`}
      style={settled && !clause.isSource ? { opacity: DIMMED_OPACITY } : undefined}
    >
      {clause.isSource ? (
        <>
          <span data-part="source-number" className={CLAUSE_NUMBER_CLASS} style={settled ? { opacity: 0 } : undefined}>
            {clause.reference}
          </span>
          <span
            data-part="source-badge"
            className="absolute -left-[58px] -top-0.5 rounded bg-seal px-1.5 py-[3px] font-mono text-[11.5px] font-medium text-paper"
            style={{ opacity: settled ? 1 : 0 }}
          >
            §{clause.reference}
          </span>
        </>
      ) : (
        <span className={CLAUSE_NUMBER_CLASS}>{clause.reference}</span>
      )}
      {clause.heading && <p className="mb-0.5 font-sans text-[13px] font-medium text-ink">{clause.heading}</p>}
      {clause.sentences.map((sentence, index) => (
        <Fragment key={sentence.text}>
          {index > 0 && " "}
          <SentenceText sentence={sentence} settled={settled} />
        </Fragment>
      ))}
    </div>
  );
}

function SentenceText({ sentence, settled }: { sentence: Sentence; settled: boolean }) {
  if (!sentence.keyPhrase) {
    return <>{sentence.text}</>;
  }
  const [before, after] = sentence.text.split(sentence.keyPhrase);
  return (
    <span
      data-part="highlight"
      className="bg-no-repeat"
      style={{ backgroundImage: HIGHLIGHT_IMAGE, backgroundSize: settled ? "100% 100%" : "0% 100%" }}
    >
      {before}
      <span data-part="key-phrase">{sentence.keyPhrase}</span>
      {after}
    </span>
  );
}
```

- [ ] **Step 4: Write the deadline result**

Create `web/src/components/signature/deadline-result.tsx`:

```tsx
import type { CSSProperties } from "react";
import { DEADLINE_EXAMPLE } from "@/content/examples";
import { TIMELINE_GEOMETRY, TIMELINE_YEARS, timelineOffset } from "./sequence-timeline";

type LabelAlignment = "start" | "center" | "end";

const ALIGNMENT_CLASS: Record<LabelAlignment, string> = {
  start: "",
  center: "-translate-x-1/2",
  end: "-translate-x-full",
};

function percentOf(isoDay: string): string {
  return `${timelineOffset(isoDay) * 100}%`;
}

export function DeadlineResult({ settled }: { settled: boolean }) {
  const example = DEADLINE_EXAMPLE;
  const hidden: CSSProperties | undefined = settled ? undefined : { opacity: 0 };
  const barStart = timelineOffset(example.noticeDayBeforeAdjustment);
  const barEnd = timelineOffset(example.termEnd);

  return (
    <div>
      <div data-part="timeline" className="relative" style={{ height: TIMELINE_GEOMETRY.height }}>
        <div
          data-part="axis"
          className="absolute inset-x-0 h-0.5 origin-left bg-ink"
          style={{ top: TIMELINE_GEOMETRY.axisTop, transform: settled ? undefined : "scaleX(0)" }}
        />
        {TIMELINE_YEARS.map((year) => (
          <span
            key={year}
            data-part="tick"
            className="absolute -translate-x-1/2 font-mono text-[11px] text-ink-faint before:absolute before:-top-3 before:left-1/2 before:h-1.5 before:w-px before:bg-ink-faint before:content-['']"
            style={{ left: percentOf(`${year}-01-01`), top: TIMELINE_GEOMETRY.axisTop + 8, ...hidden }}
          >
            {year}
          </span>
        ))}
        <TimelineDot part="start-mark" isoDay={example.termStart} hidden={hidden} />
        <TimelineLabel
          part="start-mark"
          isoDay={example.termStart}
          top={12}
          alignment="start"
          caption="Start"
          value={example.labels.termStart}
          hidden={hidden}
        />
        <div
          data-part="notice-bar"
          className="absolute origin-right rounded-[2px] bg-highlight"
          style={{
            left: `${barStart * 100}%`,
            width: `${(barEnd - barStart) * 100}%`,
            top: TIMELINE_GEOMETRY.barTop,
            height: TIMELINE_GEOMETRY.barHeight,
            ...hidden,
          }}
        />
        <TimelineDot part="end-mark" isoDay={example.termEnd} hidden={hidden} />
        <TimelineLabel
          part="end-mark"
          isoDay={example.termEnd}
          top={84}
          alignment="center"
          caption="Term ends"
          value={example.labels.termEnd}
          hidden={hidden}
        />
        <div
          data-part="pin"
          className="absolute top-[30px] h-14 w-0.5 -translate-x-1/2 origin-bottom bg-seal before:absolute before:-left-1 before:-top-1 before:size-2.5 before:rounded-full before:bg-seal before:content-['']"
          style={{ left: percentOf(example.lastDayToGiveNotice), ...hidden }}
        />
        <TimelineLabel
          part="pin-label"
          isoDay={example.lastDayToGiveNotice}
          top={0}
          alignment="end"
          caption="Last day to give notice"
          value={example.labels.lastDayToGiveNotice}
          hidden={hidden}
        />
      </div>
      <p data-part="weekend-note" className="mt-1.5 text-[13px] text-ink-soft" style={hidden}>
        {example.labels.weekendNote}
      </p>
      <div
        data-part="card"
        className="mt-2.5 origin-[30%_0] overflow-hidden rounded-xl bg-sheet shadow-[0_40px_60px_-30px_rgba(0,0,0,0.4),0_0_0_1px_rgba(23,25,30,0.1)] min-[900px]:mt-[22px]"
        style={hidden}
      >
        <div className="flex items-center gap-3.5 px-[18px] py-4">
          <div className="w-[58px] flex-none overflow-hidden rounded-[10px] border border-line text-center">
            <span className="block bg-seal py-[3px] text-[10px] font-semibold tracking-[0.08em] text-paper">
              {example.labels.calendarMonth}
            </span>
            <span className="block pb-[3px] pt-px font-serif text-[27px]">{example.labels.calendarDay}</span>
          </div>
          <div>
            <p className="font-medium">Last day to give notice</p>
            <p className="text-[13px] text-ink-soft">
              {example.labels.lastDayToGiveNotice} · {example.title} · {example.counterparty}
            </p>
          </div>
        </div>
        <div className="border-t border-line px-[18px] pb-3.5 pt-3 text-[13px]">
          <p className="font-mono text-[10.5px] uppercase tracking-[0.12em] text-ink-soft">
            Source · {example.source.reference} {example.source.heading}
          </p>
          <q
            data-part="source-quote"
            className="mt-1 block border-l-[3px] border-highlight pl-2.5 font-serif text-sm leading-[1.45] text-[#2b2e33]"
          >
            {example.source.quote}
          </q>
        </div>
      </div>
    </div>
  );
}

function TimelineDot({ part, isoDay, hidden }: { part: string; isoDay: string; hidden: CSSProperties | undefined }) {
  return (
    <span
      data-part={part}
      className="absolute size-3 -translate-x-1/2 rounded-full border-2 border-ink bg-sheet"
      style={{ left: percentOf(isoDay), top: TIMELINE_GEOMETRY.axisTop - 5, ...hidden }}
    />
  );
}

type TimelineLabelProps = {
  part: string;
  isoDay: string;
  top: number;
  alignment: LabelAlignment;
  caption: string;
  value: string;
  hidden: CSSProperties | undefined;
};

function TimelineLabel({ part, isoDay, top, alignment, caption, value, hidden }: TimelineLabelProps) {
  return (
    <span
      data-part={part}
      className={`absolute whitespace-nowrap text-[12.5px] ${ALIGNMENT_CLASS[alignment]}`}
      style={{ left: percentOf(isoDay), top, ...hidden }}
    >
      <span className="block font-mono text-[10.5px] uppercase tracking-[0.08em] text-ink-faint">{caption}</span>
      <span className="font-medium">{value}</span>
    </span>
  );
}
```

- [ ] **Step 5: Write the wire overlay**

Create `web/src/components/signature/wire-overlay.tsx`:

```tsx
export function WireOverlay() {
  return (
    <svg aria-hidden="true" className="pointer-events-none absolute inset-0 z-[5] size-full overflow-visible">
      <path
        data-part="wire-path"
        pathLength={1}
        strokeDasharray={1}
        strokeDashoffset={1}
        strokeWidth={1.5}
        className="fill-none stroke-seal"
      />
      <circle data-part="wire-start" r={3.5} opacity={0} className="fill-seal" />
      <circle data-part="wire-end" r={3.5} opacity={0} className="fill-seal" />
    </svg>
  );
}
```

- [ ] **Step 6: Check types and lint**

Run: `cd ~/contract-tracker/web && pnpm exec tsc --noEmit && pnpm lint`
Expected: no output from `tsc`, and nothing after `$ eslint`.

- [ ] **Step 7: Commit**

```bash
cd ~/contract-tracker && git add web/src/app/globals.css web/src/components/signature/hero-copy.tsx web/src/components/signature/contract-sheet.tsx web/src/components/signature/deadline-result.tsx web/src/components/signature/wire-overlay.tsx && git commit -m "Build the contract, timeline and calendar card as real, readable markup

The old scene drew papers as textures with lines for text; a visitor has to be
able to read the clause that becomes the date.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 5: The reduced-motion version

**Files:**
- Create: `web/src/components/signature/static-sequence.tsx`

- [ ] **Step 1: Write the static sequence**

Create `web/src/components/signature/static-sequence.tsx`. It shows the heading, the four steps and the settled result in normal page flow. Only the wire needs measuring.

```tsx
"use client";

import { useEffect, useRef } from "react";
import { ContractSheet } from "./contract-sheet";
import { DeadlineResult } from "./deadline-result";
import { HeroCopy } from "./hero-copy";
import { SEQUENCE_STEPS } from "./sequence-steps";
import { layoutFor } from "./sequence-timeline";
import { collectWireParts, drawWire } from "./sequence-wire";
import { WireOverlay } from "./wire-overlay";

export function StaticSequence() {
  const figureRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const figure = figureRef.current;
    if (!figure) {
      return;
    }
    const wire = collectWireParts(figure);
    let active = true;

    function draw() {
      if (figure) {
        drawWire(figure, wire, layoutFor(window.innerWidth), 1);
      }
    }

    async function drawAfterFontsLoad() {
      await document.fonts.ready;
      if (active) {
        draw();
      }
    }

    draw();
    void drawAfterFontsLoad();
    window.addEventListener("resize", draw);
    return () => {
      active = false;
      window.removeEventListener("resize", draw);
    };
  }, []);

  return (
    <section aria-labelledby="hero-title" className="page-container py-16 min-[900px]:py-24">
      <div className="max-w-[640px]">
        <HeroCopy />
      </div>
      <ol className="mt-14 grid grid-cols-2 gap-6 min-[900px]:grid-cols-4">
        {SEQUENCE_STEPS.map((step, index) => (
          <li key={step.lead}>
            <p className="font-mono text-xs tracking-[0.12em] text-ink-soft">0{index + 1}</p>
            <p className="mt-1 font-serif text-[22px] font-light leading-tight">
              {step.lead}
              {step.emphasis}
            </p>
            <p className="mt-1 text-[14.5px] text-ink-soft">{step.text}</p>
          </li>
        ))}
      </ol>
      <div ref={figureRef} className="relative mt-16 grid items-center gap-12 min-[900px]:grid-cols-2 min-[900px]:gap-20">
        <div className="mx-auto w-full max-w-[480px]">
          <ContractSheet settled />
        </div>
        <div className="pl-6 min-[900px]:pl-0">
          <DeadlineResult settled />
        </div>
        <WireOverlay />
      </div>
    </section>
  );
}
```

- [ ] **Step 2: Check types and lint**

Run: `cd ~/contract-tracker/web && pnpm exec tsc --noEmit && pnpm lint`
Expected: clean.

- [ ] **Step 3: Commit**

```bash
cd ~/contract-tracker && git add web/src/components/signature/static-sequence.tsx && git commit -m "Tell the same clause-to-date story without motion

Visitors who ask for reduced motion should still see the source and the result
side by side, not an empty stage.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 6: The animated sequence on the home page

**Files:**
- Create: `web/src/components/signature/apply-frame.ts`
- Create: `web/src/components/signature/signature-sequence.tsx`
- Modify: `web/src/app/page.tsx` (lines 1–2 and line 7)

- [ ] **Step 1: Write the frame writer**

Create `web/src/components/signature/apply-frame.ts`:

```ts
import { DEADLINE_EXAMPLE } from "@/content/examples";
import { requirePart, requireParts } from "./dom-parts";
import {
  BACK_SHEETS,
  TIMELINE_GEOMETRY,
  backSheetTransform,
  clamp01,
  layoutFor,
  lerp,
  sequenceFrame,
  timelineOffset,
} from "./sequence-timeline";
import { collectWireParts, drawWire, relativeBox, type Box, type WireParts } from "./sequence-wire";

const DOCUMENT_WIDTH = 480;
const NARROW_GUTTER = 40;
const HERO_LIFT = { wide: 40, narrow: 30 } as const;
const CAPTION_RISE = 10;
const CARD_RISE = 26;
const DIM_STRENGTH = 0.68;
const AXIS_CARRIER_HEIGHT = 8;
const CARRIER_TEXT_FADE = { start: 0.35, end: 0.8 } as const;

export type SequenceParts = {
  hero: HTMLElement;
  document: HTMLElement;
  sheet: HTMLElement;
  backSheets: HTMLElement[];
  captions: HTMLElement[];
  railMarks: HTMLElement[];
  highlights: HTMLElement[];
  keyPhrases: HTMLElement[];
  dimmed: HTMLElement[];
  sourceNumber: HTMLElement;
  sourceBadge: HTMLElement;
  timeline: HTMLElement;
  axis: HTMLElement;
  ticks: HTMLElement[];
  startMarks: HTMLElement[];
  endMarks: HTMLElement[];
  noticeBar: HTMLElement;
  pin: HTMLElement;
  pinLabel: HTMLElement;
  weekendNote: HTMLElement;
  card: HTMLElement;
  carriers: HTMLElement[];
  wire: WireParts;
};

export function collectSequenceParts(stage: HTMLElement): SequenceParts {
  return {
    hero: requirePart(stage, "hero"),
    document: requirePart(stage, "document"),
    sheet: requirePart(stage, "sheet"),
    backSheets: requireParts(stage, "back-sheet"),
    captions: requireParts(stage, "caption"),
    railMarks: requireParts(stage, "rail-mark"),
    highlights: requireParts(stage, "highlight"),
    keyPhrases: requireParts(stage, "key-phrase"),
    dimmed: requireParts(stage, "dimmed"),
    sourceNumber: requirePart(stage, "source-number"),
    sourceBadge: requirePart(stage, "source-badge"),
    timeline: requirePart(stage, "timeline"),
    axis: requirePart(stage, "axis"),
    ticks: requireParts(stage, "tick"),
    startMarks: requireParts(stage, "start-mark"),
    endMarks: requireParts(stage, "end-mark"),
    noticeBar: requirePart(stage, "notice-bar"),
    pin: requirePart(stage, "pin"),
    pinLabel: requirePart(stage, "pin-label"),
    weekendNote: requirePart(stage, "weekend-note"),
    card: requirePart(stage, "card"),
    carriers: requireParts(stage, "carrier"),
    wire: collectWireParts(stage),
  };
}

function setOpacity(elements: HTMLElement | HTMLElement[], opacity: number): void {
  for (const element of Array.isArray(elements) ? elements : [elements]) {
    element.style.opacity = String(opacity);
  }
}

function placeCarrier(carrier: HTMLElement, from: Box, to: Box, flight: number): void {
  if (flight <= 0 || flight >= 1) {
    carrier.style.opacity = "0";
    return;
  }
  const textFade = clamp01((flight - CARRIER_TEXT_FADE.start) / (CARRIER_TEXT_FADE.end - CARRIER_TEXT_FADE.start));
  carrier.style.opacity = "1";
  carrier.style.width = `${lerp(from.width, to.width, flight)}px`;
  carrier.style.height = `${lerp(from.height, to.height, flight)}px`;
  carrier.style.transform = `translate(${lerp(from.left, to.left, flight)}px, ${lerp(from.top, to.top, flight)}px)`;
  carrier.style.color = `rgba(43, 46, 51, ${1 - textFade})`;
}

export function applyFrame(stage: HTMLElement, parts: SequenceParts, progress: number): void {
  const width = stage.clientWidth;
  const height = stage.clientHeight;
  const layout = layoutFor(window.innerWidth);
  const frame = sequenceFrame(progress, layout);
  const fit = layout === "wide" ? 1 : Math.min(1, (width - NARROW_GUTTER) / DOCUMENT_WIDTH);
  const pose = frame.documentPose;

  setOpacity(parts.hero, frame.heroOpacity);
  parts.hero.style.transform = `translateY(${-HERO_LIFT[layout] * frame.heroLift}px)`;
  parts.hero.style.visibility = frame.heroOpacity === 0 ? "hidden" : "";
  parts.hero.style.pointerEvents = frame.heroOpacity < 0.5 ? "none" : "";

  parts.document.style.opacity = "1";
  parts.document.style.transform =
    `translate3d(${pose.x * width}px, ${pose.y * height}px, ${pose.z}px) ` +
    `rotateX(${pose.rotateX}deg) rotateZ(${pose.rotateZ}deg) scale(${pose.scale * fit})`;
  const lift = frame.documentLift;
  parts.sheet.style.boxShadow =
    `0 ${lerp(24, 70, lift)}px ${lerp(40, 100, lift)}px -36px rgba(23, 25, 30, ${lerp(0.3, 0.42, lift)}), ` +
    "0 0 0 1px rgba(23, 25, 30, 0.05)";
  parts.backSheets.forEach((sheet, index) => {
    sheet.style.transform = backSheetTransform(BACK_SHEETS[index], frame.backSheetsSpread);
    sheet.style.opacity = String(frame.backSheetsOpacity);
  });

  parts.captions.forEach((caption, index) => {
    const opacity = frame.captionOpacities[index];
    caption.style.opacity = String(opacity);
    caption.style.transform = `translateY(${(1 - opacity) * CAPTION_RISE}px)`;
    caption.style.visibility = opacity === 0 ? "hidden" : "";
  });
  parts.railMarks.forEach((mark, index) => {
    mark.dataset.active = String(index === frame.activeStep);
  });

  parts.highlights.forEach((highlight, index) => {
    highlight.style.backgroundSize = `${frame.highlights[index] * 100}% 100%`;
  });
  setOpacity(parts.dimmed, 1 - DIM_STRENGTH * frame.dim);
  setOpacity(parts.sourceBadge, frame.sourceBadge);
  setOpacity(parts.sourceNumber, 1 - frame.sourceBadge);

  parts.axis.style.transform = `scaleX(${frame.axis})`;
  setOpacity(parts.ticks, frame.axis);
  setOpacity(parts.startMarks, frame.startMark);
  setOpacity(parts.endMarks, frame.endMark);
  parts.noticeBar.style.opacity = frame.noticeBar > 0 ? "1" : "0";
  parts.noticeBar.style.transform = `scaleX(${lerp(0.4, 1, frame.noticeBar)})`;
  setOpacity(parts.pin, frame.pin);
  parts.pin.style.transform = `scaleY(${frame.pin})`;
  setOpacity(parts.pinLabel, frame.pinLabel);
  setOpacity(parts.weekendNote, frame.weekendNote);
  setOpacity(parts.card, frame.card);
  parts.card.style.transform = `translateY(${(1 - frame.card) * CARD_RISE}px) scale(${lerp(0.94, 1, frame.card)})`;

  const origin = stage.getBoundingClientRect();
  const timeline = relativeBox(parts.timeline, origin);
  const barStart = timelineOffset(DEADLINE_EXAMPLE.noticeDayBeforeAdjustment);
  const barEnd = timelineOffset(DEADLINE_EXAMPLE.termEnd);
  const [termPhrase, noticePhrase] = parts.keyPhrases;
  const [termCarrier, noticeCarrier] = parts.carriers;
  placeCarrier(
    termCarrier,
    relativeBox(termPhrase, origin),
    {
      left: timeline.left,
      top: timeline.top + TIMELINE_GEOMETRY.axisTop - AXIS_CARRIER_HEIGHT / 2,
      width: timeline.width,
      height: AXIS_CARRIER_HEIGHT,
    },
    frame.termFlight,
  );
  placeCarrier(
    noticeCarrier,
    relativeBox(noticePhrase, origin),
    {
      left: timeline.left + barStart * timeline.width,
      top: timeline.top + TIMELINE_GEOMETRY.barTop,
      width: (barEnd - barStart) * timeline.width,
      height: TIMELINE_GEOMETRY.barHeight,
    },
    frame.noticeFlight,
  );

  drawWire(stage, parts.wire, layout, frame.wire);
}
```

- [ ] **Step 2: Write the sequence component**

Create `web/src/components/signature/signature-sequence.tsx`:

```tsx
"use client";

import Link from "next/link";
import { useEffect, useRef, useSyncExternalStore } from "react";
import { DEADLINE_EXAMPLE, keyPhrasesOf } from "@/content/examples";
import { applyFrame, collectSequenceParts } from "./apply-frame";
import { ContractSheet } from "./contract-sheet";
import { DeadlineResult } from "./deadline-result";
import { HeroCopy } from "./hero-copy";
import { SEQUENCE_STEPS } from "./sequence-steps";
import { SETTLE_THRESHOLD, SMOOTHING, clamp01 } from "./sequence-timeline";
import { StaticSequence } from "./static-sequence";
import { WireOverlay } from "./wire-overlay";

const HEADER_HEIGHT = 72;
const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";

function subscribeToMotionPreference(onChange: () => void): () => void {
  const query = window.matchMedia(REDUCED_MOTION_QUERY);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

function prefersReducedMotion(): boolean {
  return window.matchMedia(REDUCED_MOTION_QUERY).matches;
}

export function SignatureSequence() {
  const reducedMotion = useSyncExternalStore(subscribeToMotionPreference, prefersReducedMotion, () => false);
  return reducedMotion ? <StaticSequence /> : <AnimatedSequence />;
}

function AnimatedSequence() {
  const trackRef = useRef<HTMLElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const track = trackRef.current;
    const stage = stageRef.current;
    if (!track || !stage) {
      return;
    }
    const parts = collectSequenceParts(stage);
    let target = 0;
    let current = 0;
    let frameRequest = 0;
    let active = true;

    function readScroll() {
      if (!track) {
        return;
      }
      const scrollable = track.offsetHeight - (window.innerHeight - HEADER_HEIGHT);
      target = scrollable > 0 ? clamp01((HEADER_HEIGHT - track.getBoundingClientRect().top) / scrollable) : 0;
    }

    function render() {
      if (stage) {
        applyFrame(stage, parts, current);
      }
    }

    // The loop stops once the sequence has settled, so nothing runs while the stage is off screen.
    function step() {
      current += (target - current) * SMOOTHING;
      if (Math.abs(target - current) < SETTLE_THRESHOLD) {
        current = target;
      }
      render();
      frameRequest = current === target ? 0 : requestAnimationFrame(step);
    }

    function handleScroll() {
      readScroll();
      if (frameRequest === 0) {
        frameRequest = requestAnimationFrame(step);
      }
    }

    function handleResize() {
      readScroll();
      render();
    }

    async function renderAfterFontsLoad() {
      await document.fonts.ready;
      if (active) {
        render();
      }
    }

    readScroll();
    current = target;
    render();
    void renderAfterFontsLoad();
    window.addEventListener("scroll", handleScroll, { passive: true });
    window.addEventListener("resize", handleResize);
    return () => {
      active = false;
      cancelAnimationFrame(frameRequest);
      window.removeEventListener("scroll", handleScroll);
      window.removeEventListener("resize", handleResize);
    };
  }, []);

  return (
    <section ref={trackRef} aria-labelledby="hero-title" className="relative h-[300vh] min-[900px]:h-[340vh]">
      <div
        ref={stageRef}
        className="sticky top-[72px] h-[calc(100svh-72px)] overflow-hidden [perspective:1600px]"
      >
        <div
          data-part="hero"
          className="absolute inset-x-5 top-[6vh] z-10 min-[900px]:inset-x-auto min-[900px]:left-[max(20px,calc((100vw-1180px)/2+24px))] min-[900px]:top-1/2 min-[900px]:w-[min(520px,42vw)] min-[900px]:-translate-y-1/2"
        >
          <HeroCopy />
        </div>
        <SequenceCaptions />
        <ol className="sr-only">
          {SEQUENCE_STEPS.map((step) => (
            <li key={step.lead}>
              {step.lead}
              {step.emphasis} {step.text}
            </li>
          ))}
        </ol>
        <div
          aria-hidden="true"
          className="absolute right-7 top-1/2 z-10 hidden -translate-y-1/2 flex-col gap-2.5 min-[900px]:flex"
        >
          {SEQUENCE_STEPS.map((step, index) => (
            <i
              key={step.lead}
              data-part="rail-mark"
              data-active={index === 0}
              className="block h-[26px] w-0.5 rounded-sm bg-ink/15 transition-all duration-300 data-[active=true]:h-[42px] data-[active=true]:bg-ink"
            />
          ))}
        </div>
        <div
          data-part="document"
          className="absolute left-1/2 top-[52%] z-[2] w-[480px] -translate-x-1/2 -translate-y-1/2 opacity-0 transition-opacity duration-300 [transform-style:preserve-3d] will-change-transform"
        >
          <ContractSheet settled={false} />
        </div>
        <div className="absolute inset-x-5 top-1/2 z-[3] pl-6 min-[900px]:inset-x-auto min-[900px]:left-[53%] min-[900px]:top-[28%] min-[900px]:w-[min(36vw,470px)] min-[900px]:pl-0">
          <DeadlineResult settled={false} />
        </div>
        <WireOverlay />
        {keyPhrasesOf(DEADLINE_EXAMPLE.clauses).map((phrase) => (
          <span
            key={phrase}
            data-part="carrier"
            aria-hidden="true"
            className="pointer-events-none absolute left-0 top-0 z-[6] overflow-hidden whitespace-nowrap rounded-[2px] bg-highlight/90 px-0.5 font-serif text-[15px] leading-[1.3] text-[#2b2e33] opacity-0 shadow-[0_10px_24px_-12px_rgba(0,0,0,0.35)]"
          >
            {phrase}
          </span>
        ))}
      </div>
    </section>
  );
}

function SequenceCaptions() {
  return (
    <div aria-hidden="true" className="pointer-events-none absolute inset-x-0 top-[3vh] z-10 min-[900px]:top-[5vh]">
      {SEQUENCE_STEPS.map((step, index) => (
        <div key={step.lead} data-part="caption" className="absolute inset-x-0 px-5 text-center opacity-0">
          <p className="font-mono text-xs tracking-[0.12em] text-ink-soft">
            0{index + 1} / 0{SEQUENCE_STEPS.length}
          </p>
          <p className="mt-2 font-serif text-2xl font-light leading-[1.1] tracking-[-0.02em] min-[900px]:text-[clamp(26px,2.8vw,38px)]">
            {step.lead}
            {step.emphasis && <em className="text-seal">{step.emphasis}</em>}
          </p>
          <p className="mt-1.5 text-[15.5px] text-ink-soft">{step.text}</p>
          {index === SEQUENCE_STEPS.length - 1 && (
            <Link
              href="/free-check"
              tabIndex={-1}
              className="pointer-events-auto mt-[18px] hidden rounded-lg bg-ink px-5 py-3 text-[15px] font-medium text-paper hover:bg-ink/85 min-[900px]:inline-block"
            >
              Request a free check
            </Link>
          )}
        </div>
      ))}
    </div>
  );
}
```

- [ ] **Step 3: Put it on the home page**

In `web/src/app/page.tsx`, replace the line:

```tsx
import { HeroSection } from "@/components/hero/hero-section";
```

with:

```tsx
import { SignatureSequence } from "@/components/signature/signature-sequence";
```

Then replace `<HeroSection />` with `<SignatureSequence />`. Leave the rest of the page as it is. Step 3 of the spec rebuilds it.

- [ ] **Step 4: Check types, lint and tests**

Run: `cd ~/contract-tracker/web && pnpm exec tsc --noEmit && pnpm lint && pnpm test`
Expected: `tsc` and `eslint` clean. All test files pass, including the old `scene-timeline.test.ts`, which goes in Task 7.

- [ ] **Step 5: Look at it once**

Open `http://localhost:3000/` in Playwright at 1280 × 900. The heading and both buttons must show at once, and the contract must fade in on the right. Scroll to the bottom of the sequence. The calendar card and the wire must be visible. If either is missing, check the browser console for a `Missing element with data-part=` error.

- [ ] **Step 6: Commit**

```bash
cd ~/contract-tracker && git add web/src/components/signature/apply-frame.ts web/src/components/signature/signature-sequence.tsx web/src/app/page.tsx && git commit -m "Open the home page with a contract that turns into its notice date

Visitors found the page empty; now the first scroll demonstrates the service on
a clause they can read.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

---

### Task 7: Remove the 3D hero

**Files:**
- Delete: `web/src/components/hero/` (all 14 files)
- Modify: `web/package.json`, `web/pnpm-lock.yaml`

- [ ] **Step 1: Confirm nothing else uses it**

Run: `cd ~/contract-tracker/web && grep -rn "components/hero\|@react-three\|from \"three\"" src`
Expected: matches only inside `src/components/hero/`.

- [ ] **Step 2: Delete the folder**

```bash
cd ~/contract-tracker && git rm -r -q web/src/components/hero && git status --short
```

Expected: 14 lines starting with `D  web/src/components/hero/`.

- [ ] **Step 3: Remove the 3D packages**

Run: `cd ~/contract-tracker/web && pnpm remove three @react-three/fiber @types/three`
Expected: the three packages disappear from `package.json`.

- [ ] **Step 4: Check types, lint, tests and build**

Run: `cd ~/contract-tracker/web && pnpm exec tsc --noEmit && pnpm lint && pnpm test && pnpm build`
Expected:
- `tsc` and `eslint` are clean.
- Tests: 4 files pass (`examples`, `sequence-timeline`, `sequence-wire` and `services`).
- The build ends with the route table and no errors.

- [ ] **Step 5: Commit**

```bash
cd ~/contract-tracker && git add web/package.json web/pnpm-lock.yaml && git commit -m "Drop three.js now that the hero is plain HTML

The 3D scene could not show readable text, and nothing else on the site needs
WebGL.

Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
```

`git rm` already staged the deleted folder, so it is part of this commit. Check with `git show --stat HEAD`.

---

### Task 8: Verify in the browser

**Files:** none unless a check fails. Any fix gets its own commit with a message that says what was wrong.

- [ ] **Step 1: Screenshots across the sequence**

Load `mcp__playwright__browser_run_code_unsafe` with ToolSearch. Then run this, which saves screenshots under `.playwright-mcp/` (gitignored):

```js
async (page) => {
  const results = [];
  for (const [label, width, height] of [["desktop", 1280, 900], ["mobile", 390, 844]]) {
    await page.setViewportSize({ width, height });
    await page.emulateMedia({ reducedMotion: "no-preference" });
    await page.goto("http://localhost:3000/");
    await page.waitForTimeout(1000);
    const [top, scrollable] = await page.evaluate(() => {
      const track = document.querySelector("section[aria-labelledby='hero-title']");
      return [track.offsetTop - 72, track.offsetHeight - (innerHeight - 72)];
    });
    for (const progress of [0, 0.4, 0.56, 0.8, 1]) {
      await page.evaluate((y) => window.scrollTo(0, y), top + scrollable * progress);
      await page.waitForTimeout(1200);
      const overflow = await page.evaluate(() => document.documentElement.scrollWidth > innerWidth);
      const file = `.playwright-mcp/sequence-${label}-${Math.round(progress * 100)}.png`;
      await page.screenshot({ path: file });
      results.push({ file, overflow });
    }
  }
  return results;
};
```

Expected: every result has `overflow: false`. Open each screenshot with Read and check against the spec:

| p | Desktop | Mobile |
|---|---|---|
| 0 | Heading and two buttons on the left, tilted contract on the right | Heading and buttons on top, contract below |
| 0.4 | Contract centred and flat, 4.2 being highlighted, other clauses dimmed, caption "02 / 04" | Same, stacked |
| 0.56 | Contract moving left, a yellow phrase in flight | Contract moving up |
| 0.8 | Timeline with the bar and the pin at "Fri 29 Sep 2028" | Timeline below the contract |
| 1 | Calendar card with the wire from the highlighted sentence to the quote, caption "04 / 04" with button | Same, and the wire runs down the left margin without crossing any label |

- [ ] **Step 2: Reduced motion**

```js
async (page) => {
  await page.setViewportSize({ width: 1280, height: 900 });
  await page.emulateMedia({ reducedMotion: "reduce" });
  await page.goto("http://localhost:3000/");
  await page.waitForTimeout(1000);
  await page.screenshot({ path: ".playwright-mcp/sequence-reduced.png", fullPage: true });
  await page.emulateMedia({ reducedMotion: "no-preference" });
};
```

Expected:
- the heading and buttons
- four steps in a row
- the contract with 4.2 highlighted, beside the timeline and the card, with the wire drawn
- no empty band anywhere on the page

- [ ] **Step 3: Console and keyboard**

- Run `mcp__playwright__browser_console_messages`. Expected: no errors.
- Press Tab from the top of the page. Expected: focus goes to the header links, then "Request a free check", then "See an example". The hidden caption button is never focused.

- [ ] **Step 4: Full check**

Run: `cd ~/contract-tracker/web && pnpm exec tsc --noEmit && pnpm lint && pnpm test`
Expected: clean, with all tests passing.

- [ ] **Step 5: Hand over**

Report to the owner:
- the screenshots for p = 0, 0.56 and 1 on desktop and mobile
- anything that differs from the prototype

Do not merge. The owner decides after looking at it on `localhost:3000`.
