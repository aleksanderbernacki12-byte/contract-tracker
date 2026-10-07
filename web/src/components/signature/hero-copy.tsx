import Link from "next/link";

export function HeroCopy({ titleId }: { titleId: string }) {
  return (
    <>
      <h1 id={titleId} className="text-[40px] leading-[0.98] min-[900px]:text-[clamp(46px,5.4vw,78px)]">
        Know what you owe. <em className="text-seal">And when to act.</em>
      </h1>
      <p className="mt-3 max-w-[26em] text-base text-ink-soft min-[900px]:mt-[22px] min-[900px]:text-lg">
        We check contract deadlines and invoice prices against what you signed, with the source clause attached.
      </p>
      <div data-part="hero-actions" className="mt-[18px] flex flex-wrap gap-3 min-[900px]:mt-[30px]">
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
