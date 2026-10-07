import Link from "next/link";
import { SignatureSequence } from "@/components/signature/signature-sequence";
import { InvoiceComparison } from "@/components/invoice-comparison";

export default function HomePage() {
  return (
    <>
      <SignatureSequence />
      <InvoiceComparison />

      <section className="page-container py-32 text-center md:py-44">
        <h2 className="mx-auto max-w-[16em] text-[clamp(36px,5vw,68px)] leading-[1.02]">
          AI proposes. Software verifies. <em className="text-seal">A person approves.</em>
        </h2>
        <p className="mx-auto mt-6 max-w-[34em] text-lg text-ink-soft">
          Software recomputes every date and amount. When a document is unclear, we say so instead of guessing.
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
