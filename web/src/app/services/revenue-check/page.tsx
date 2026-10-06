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
