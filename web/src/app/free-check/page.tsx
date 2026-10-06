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

export default async function FreeCheckPage({ searchParams }: PageProps<"/free-check">) {
  const { interest } = await searchParams;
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
        <PilotRequestForm revenueCheckInterest={interest === "revenue-check"} />
      </div>
    </section>
  );
}
