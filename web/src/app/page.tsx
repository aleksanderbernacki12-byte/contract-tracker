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
