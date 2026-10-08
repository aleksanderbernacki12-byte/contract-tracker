# Formulärets lägen Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task (the owner runs plans inline, without subagents). Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give the `/free-check` form a sending state, a confirmation that replaces the form, a readable database error that keeps the fields, and checkboxes aligned to their first line.

**Architecture:** The server action returns a discriminated state. `invalid` and `failed` carry the submitted fields, because React 19 resets the form after every action; the form uses them as default values. `sent` swaps the form for a confirmation box.

**Tech Stack:** Next.js 16 server actions, React 19 `useActionState`, `@neondatabase/serverless`, Vitest.

Spec: `docs/superpowers/specs/2026-10-08-formularlagen-design.md`

---

### Task 1: Server action returns fields and catches database errors

**Files:**
- Modify: `web/src/lib/pilot-request.ts`
- Modify: `web/src/app/free-check/actions.ts`
- Modify: `web/vitest.config.ts`
- Create: `web/src/app/free-check/actions.test.ts`

- [ ] **Step 1: Write the failing test**

```ts
import { afterEach, describe, expect, it, vi } from "vitest";
import { requestPilot } from "./actions";

function formData(fields: Record<string, string | string[]>): FormData {
  const data = new FormData();
  for (const [name, value] of Object.entries(fields)) {
    for (const item of [value].flat()) data.append(name, item);
  }
  return data;
}

describe("requestPilot", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it("hands back what was typed when the request is invalid", async () => {
    const state = await requestPilot({ status: "idle" }, formData({ email: "anna", company: "Northwind", checks: "invoice-check" }));
    expect(state).toEqual({ status: "invalid", fields: { email: "anna", company: "Northwind", checks: ["invoice-check"] } });
  });

  it("reports a failure and keeps the fields when the database cannot be reached", async () => {
    vi.stubEnv("DATABASE_URL", "");
    const logged = vi.spyOn(console, "error").mockImplementation(() => {});
    const state = await requestPilot(
      { status: "idle" },
      formData({ email: "anna@northwind.example", company: "Northwind", checks: "invoice-check" }),
    );
    expect(state).toEqual({
      status: "failed",
      fields: { email: "anna@northwind.example", company: "Northwind", checks: ["invoice-check"] },
    });
    expect(logged).toHaveBeenCalledOnce();
  });
});
```

- [ ] **Step 2: Run it and see it fail**

Run: `cd web && pnpm vitest run src/app/free-check`
Expected: FAIL. The `@/` import may not resolve, and the action returns `{ status: "invalid" }` without fields.

- [ ] **Step 3: Let Vitest resolve `@/`**

`web/vitest.config.ts`:

```ts
import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

export default defineConfig({
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  test: {
    environment: "node",
    include: ["src/**/*.test.ts"],
  },
});
```

- [ ] **Step 4: Read the raw fields in `pilot-request.ts`**

Add, and have `parsePilotRequest` start from it:

```ts
export type PilotRequestFields = { email: string; company: string; checks: string[] };

export function readPilotRequestFields(formData: FormData): PilotRequestFields {
  return {
    email: String(formData.get("email") ?? ""),
    company: String(formData.get("company") ?? ""),
    checks: formData.getAll("checks").map(String),
  };
}

export function parsePilotRequest(formData: FormData): { ok: true; request: PilotRequest } | { ok: false } {
  const fields = readPilotRequestFields(formData);
  const email = fields.email.trim().toLowerCase();
  const company = fields.company.trim();
  const submittedChecks = [...new Set(fields.checks)];
  // …the rest is unchanged
}
```

- [ ] **Step 5: Return fields and catch errors in `actions.ts`**

```ts
"use server";

import { neon } from "@neondatabase/serverless";
import { parsePilotRequest, readPilotRequestFields, type PilotRequestFields } from "@/lib/pilot-request";

export type PilotRequestState =
  | { status: "idle" | "sent" }
  | { status: "invalid" | "failed"; fields: PilotRequestFields };

export async function requestPilot(_previousState: PilotRequestState, formData: FormData): Promise<PilotRequestState> {
  const fields = readPilotRequestFields(formData);
  const parsed = parsePilotRequest(formData);
  if (!parsed.ok) return { status: "invalid", fields };

  const { email, company, checks } = parsed.request;
  try {
    const sql = neon(process.env.DATABASE_URL!);
    await sql`INSERT INTO pilot_requests (email, company, checks) VALUES (${email}, ${company}, ${checks})`;
  } catch (error) {
    console.error("Could not save a pilot request", error);
    return { status: "failed", fields };
  }
  return { status: "sent" };
}
```

- [ ] **Step 6: Run the tests**

Run: `cd web && pnpm test`
Expected: all pass (55 earlier + 2 new). `tsc --noEmit` will fail until Task 2, because the form still indexes `statusMessages` by the old union.

### Task 2: The form shows sending, sent and failed

**Files:**
- Modify: `web/src/components/pilot-request-form.tsx`

- [ ] **Step 1: Replace the component body**

```tsx
const statusMessages: Record<"idle" | "invalid" | "failed", string> = {
  idle: "",
  invalid: "Check the email address and company name, and tick at least one check.",
  failed: "Something went wrong on our side, and nothing was saved. Please try again in a minute.",
};

export function PilotRequestForm({ revenueCheckInterest }: { revenueCheckInterest: boolean }) {
  const [state, formAction, pending] = useActionState<PilotRequestState, FormData>(requestPilot, { status: "idle" });
  if (state.status === "sent") {
    return (
      <div role="status" className="grid gap-2 text-left">
        <p className="font-serif text-[28px] leading-tight text-ink">Request received.</p>
        <p className="text-[15px] text-ink-soft">We’ll reply by email within two working days.</p>
      </div>
    );
  }
  const fields = state.status === "idle" ? null : state.fields;
  return (
    <form action={formAction} className="grid gap-4 text-left">
      {/* email and company inputs get defaultValue={fields?.email} and defaultValue={fields?.company} */}
      {/* each checkbox: */}
      <label key={option.value} className="flex items-start gap-2.5 text-[15px] text-ink-soft">
        <input
          type="checkbox"
          name="checks"
          value={option.value}
          defaultChecked={fields ? fields.checks.includes(option.value) : option.value === "revenue-check" ? revenueCheckInterest : true}
          className="mt-[3px] size-4 shrink-0 accent-seal"
        />
        {option.label}
      </label>
      {/* button text: {pending ? "Sending…" : "Request a free check"} */}
      {/* status paragraph: {statusMessages[state.status]} */}
    </form>
  );
}
```

The rest of the markup (field labels, legend, the data processing note) stays as it is.

- [ ] **Step 2: Typecheck, lint, test**

Run: `cd web && pnpm exec tsc --noEmit && pnpm lint && pnpm test`
Expected: clean, 57 tests.

- [ ] **Step 3: Check in the browser (dev server without `DATABASE_URL`)**

At 320 and 1280 px on `/free-check`:
- Untick every box and submit. The invalid message shows, and the email and company are still filled in.
- Fill it in correctly and submit. The button reads "Sending…" while it waits. Then the failed message shows, and the fields and boxes keep their values.
- The Revenue check box lines up with the first line of its label at 320 px.

If the fields come back empty after a submit, React reset the form before the new defaults rendered. Fix it by adding `key={submissionCount}` to the `<form>`, counting submissions in state.

- [ ] **Step 4: Commit**

```bash
git add web/vitest.config.ts web/src/lib/pilot-request.ts web/src/app/free-check/actions.ts web/src/app/free-check/actions.test.ts web/src/components/pilot-request-form.tsx docs/superpowers/plans/2026-10-08-formularlagen.md
git commit -m "Keep what a visitor typed when a free-check request fails"
```
