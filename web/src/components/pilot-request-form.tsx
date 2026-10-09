"use client";

import Link from "next/link";
import { useActionState } from "react";
import { requestPilot, type PilotRequestState } from "@/app/free-check/actions";
import { CHECK_OPTIONS } from "@/lib/pilot-request";

const inputClass =
  "w-full rounded-lg border border-line bg-card px-3.5 py-3 text-[15px] text-ink focus:border-transparent focus:outline-2 focus:-outline-offset-1 focus:outline-ink";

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
  const fields = "fields" in state ? state.fields : null;
  return (
    <form action={formAction} className="grid gap-4 text-left">
      <div className="grid gap-4 sm:grid-cols-2">
        <label className="grid gap-1.5 text-sm font-medium">
          Work email
          <input type="email" name="email" required autoComplete="email" placeholder="you@company.com" defaultValue={fields?.email} className={inputClass} />
        </label>
        <label className="grid gap-1.5 text-sm font-medium">
          Company
          <input type="text" name="company" required autoComplete="organization" placeholder="Company name" defaultValue={fields?.company} className={inputClass} />
        </label>
      </div>

      <div aria-hidden="true" className="absolute -left-[9999px]">
        <label>
          Leave this field empty
          <input type="text" name="website" tabIndex={-1} autoComplete="off" />
        </label>
      </div>

      <fieldset className="grid gap-2">
        <legend className="mb-1.5 text-sm font-medium">What should we check?</legend>
        {CHECK_OPTIONS.map((option) => (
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
        ))}
      </fieldset>

      <button type="submit" disabled={pending} className="mt-1 cursor-pointer rounded-lg bg-ink px-[18px] py-3 text-[15px] font-medium text-paper hover:bg-ink/85 disabled:cursor-wait disabled:opacity-70">
        {pending ? "Sending…" : "Request a free check"}
      </button>
      <p role="status" className="text-[14px] font-medium text-ink empty:hidden">
        {statusMessages[state.status]}
      </p>
      <p className="text-[13px] text-ink-faint">
        No documents go through this form. We reply by email with the address to forward them to. Documents you
        send are handled under our{" "}
        <Link href="/data-processing" className="underline underline-offset-4">
          data processing terms
        </Link>
        .
      </p>
    </form>
  );
}
