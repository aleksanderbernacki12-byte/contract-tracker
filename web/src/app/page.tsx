import Link from "next/link";
import { PilotRequestForm } from "@/components/pilot-request-form";

const steps = [
  {
    title: "Request a check",
    body: "Tell us your work email and what you want checked. It takes a minute.",
  },
  {
    title: "Forward your documents",
    body: "We reply with the address. Forward a signed contract, and an invoice issued under it if you have one. PDF or text.",
  },
  {
    title: "Get a checked answer",
    body: "Within two working days. Every figure comes with the clause it rests on, and a person reviews every answer.",
  },
];

const tools = [
  {
    title: "Contract deadlines",
    body: "Notice deadlines, renewals and extension options, sent back as calendar invites.",
    href: "/contract-deadlines",
    note: null,
  },
  {
    title: "Invoice against contract",
    body: "Prices above the agreed rate, index increases beyond the clause, and billing outside the contract period, each with the exact amount.",
    href: "/invoice-check",
    note: "Index checks support Swedish CPI (KPI) for now.",
  },
];

const cardShadow = "shadow-[0_1px_0_rgba(30,42,36,0.04),0_12px_32px_-18px_rgba(30,42,36,0.25)]";

export default function HomePage() {
  return (
    <>
      <section className="page-container grid items-center gap-14 pb-24 pt-6 md:grid-cols-[1.05fr_0.95fr] md:pt-14">
        <div>
          <div className="eyebrow">Free pilot · Contracts and invoices</div>
          <h1 className="text-[clamp(42px,5.4vw,64px)] leading-[1.04]">
            Forward it.
            <br />
            <em className="text-forest">We handle it.</em>
          </h1>
          <p className="mb-8 mt-6 max-w-[30em] text-[19px] text-ink-soft">
            Send us a signed contract and a supplier invoice. We find your notice deadlines and check
            the invoice against what you agreed to pay.
          </p>
          <div className="flex flex-wrap items-center gap-3">
            <Link
              href="#pilot"
              className="rounded-lg bg-forest px-[18px] py-3 text-[15px] font-semibold text-paper hover:bg-forest-dark"
            >
              Request a free check
            </Link>
            <Link
              href="#how"
              className="rounded-lg border border-line bg-card px-[18px] py-3 text-[15px] font-semibold"
            >
              How it works
            </Link>
          </div>
          <p className="mt-4 text-[13px] text-ink-faint">
            Free during the pilot. A personal reply within two working days.
          </p>
        </div>

        <div className="flex flex-col gap-3.5" aria-hidden="true">
          <div className={`rounded-xl border border-line bg-card px-[18px] py-4 text-sm ${cardShadow}`}>
            <div className="mb-1.5 flex justify-between text-[12.5px] text-ink-faint">
              <span>To: contracts@forwardly.com</span>
              <span>09:41</span>
            </div>
            <div className="font-semibold">Fwd: Signed cleaning agreement</div>
            <div className="mt-2.5 inline-flex items-center gap-2 rounded-[7px] border border-line bg-paper px-2.5 py-1.5 text-[12.5px] text-ink-soft">
              <b className="rounded-[3px] bg-[#b4432f] px-1 py-0.5 text-[9.5px] tracking-wider text-white">
                PDF
              </b>
              Cleaning-agreement-signed.pdf
            </div>
          </div>

          <div className="flex items-center gap-2.5 pl-[22px] text-[12.5px] text-ink-faint before:h-[26px] before:w-px before:bg-[repeating-linear-gradient(var(--color-ink-faint)_0_3px,transparent_3px_6px)]">
            Forwardly replies
          </div>

          <div className={`rounded-xl border border-line bg-card px-[18px] py-4 md:ml-7 ${cardShadow}`}>
            <div className="grid grid-cols-[auto_1fr] items-center gap-4">
              <div className="w-[58px] overflow-hidden rounded-[9px] border border-line text-center">
                <div className="bg-forest py-[3px] text-[11px] font-semibold tracking-[0.08em] text-paper">
                  SEP
                </div>
                <div className="font-serif text-[28px] leading-tight">30</div>
                <div className="pb-1 text-[10.5px] text-ink-faint">2026</div>
              </div>
              <div>
                <div className="text-[15px] font-semibold">Notice deadline — added to your calendar</div>
                <div className="mt-0.5 text-[13px] text-ink-soft">Cleaning agreement · based on §4</div>
              </div>
            </div>
            <blockquote className="mt-3.5 border-l-2 border-forest pl-3 font-serif text-base italic text-ink-soft">
              “…may be terminated with three months’ notice…”
            </blockquote>
          </div>
        </div>
      </section>

      <section id="how" className="bg-paper-deep py-20 md:py-24">
        <div className="page-container">
          <div className="mb-12 max-w-[640px]">
            <div className="eyebrow">How it works</div>
            <h2 className="text-[clamp(32px,3.6vw,44px)] leading-[1.1]">Three steps, no login.</h2>
          </div>
          <ol className="grid gap-6 md:grid-cols-3">
            {steps.map((step, index) => (
              <li key={step.title} className="rounded-[14px] border border-line bg-card p-7">
                <div className="mb-[18px] grid size-[30px] place-items-center rounded-full border border-forest font-serif text-[15px] text-forest">
                  {index + 1}
                </div>
                <h3 className="mb-2 text-2xl">{step.title}</h3>
                <p className="text-[15.5px] text-ink-soft">{step.body}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section id="features" className="py-20 md:py-24">
        <div className="page-container">
          <div className="mb-12 max-w-[640px]">
            <div className="eyebrow">What we check</div>
            <h2 className="text-[clamp(32px,3.6vw,44px)] leading-[1.1]">
              Two checks, one email.
            </h2>
            <p className="mt-4 text-lg text-ink-soft">
              Send one or both. Each check is free during the pilot.
            </p>
          </div>
          <div className="grid gap-6 md:grid-cols-2">
            {tools.map((tool) => (
              <div key={tool.title} className="flex flex-col rounded-[14px] border border-line bg-card p-7">
                <span className="mb-4 self-start rounded-full bg-forest-soft px-2.5 py-0.5 text-xs font-semibold text-forest">
                  Free in the pilot
                </span>
                <h3 className="mb-2 text-2xl">{tool.title}</h3>
                <p className="flex-1 text-[15.5px] text-ink-soft">{tool.body}</p>
                {tool.note && <p className="mt-3 text-[13px] text-ink-faint">{tool.note}</p>}
                <Link href={tool.href} className="mt-5 text-[14.5px] font-semibold text-forest hover:underline">
                  Learn more →
                </Link>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section id="trust" className="bg-paper-deep py-20 md:py-24">
        <div className="page-container grid items-center gap-14 md:grid-cols-[0.9fr_1.1fr]">
          <div>
            <div className="eyebrow">Why trust it</div>
            <h2 className="text-[clamp(32px,3.6vw,44px)] leading-[1.1]">
              AI proposes. Software verifies. You decide.
            </h2>
            <p className="mt-4 text-lg text-ink-soft">
              Every figure comes with the sentence it came from. When a document is unclear, we say
              so instead of guessing. During the pilot, a person reviews every answer before it
              reaches you.
            </p>
            <Link href="/security" className="mt-6 inline-block text-[15px] font-semibold text-forest hover:underline">
              How we handle your documents →
            </Link>
          </div>

          <div
            className="rounded-[14px] border border-line bg-card p-[22px] shadow-[0_20px_48px_-28px_rgba(30,42,36,0.35)]"
            aria-hidden="true"
          >
            <span className="mb-3 inline-block rounded-full bg-ochre-soft px-2.5 py-1 text-xs font-semibold text-ochre">
              Needs a second look
            </span>
            <h4 className="mb-2.5 font-semibold">We found two different notice periods in this contract.</h4>
            <div className="my-3.5 grid gap-2.5 sm:grid-cols-2">
              <div className="rounded-[9px] border border-line p-3 text-[13.5px] text-ink-soft">
                <b className="mb-1 block text-[13px] text-ink">§5 Termination</b>
                <span className="font-serif text-[15.5px] text-ochre">3 months</span> before end of term
              </div>
              <div className="rounded-[9px] border border-line p-3 text-[13.5px] text-ink-soft">
                <b className="mb-1 block text-[13px] text-ink">Appendix 2</b>
                <span className="font-serif text-[15.5px] text-ochre">6 months</span> before end of term
              </div>
            </div>
            <p className="text-[14.5px] text-ink-soft">
              Nothing has been added to your calendar yet. You get the invites once the right date is
              confirmed.
            </p>
          </div>
        </div>
      </section>

      <section id="pilot" className="scroll-mt-6 py-24 md:py-28">
        <div className="page-container grid gap-12 md:grid-cols-[0.9fr_1.1fr]">
          <div>
            <div className="eyebrow">Free pilot</div>
            <h2 className="text-[clamp(36px,4.4vw,54px)] leading-[1.08]">Get a free check.</h2>
            <p className="mt-4 text-lg text-ink-soft">
              We are testing Forwardly with a small number of companies. You get a checked answer
              for free. We get to learn from real documents.
            </p>
            <ul className="mt-6 grid gap-2 text-[15.5px] text-ink-soft">
              <li>· A personal reply within two working days</li>
              <li>· No login, no card, no commitment</li>
              <li>· English and Swedish documents</li>
            </ul>
          </div>
          <div className="rounded-[14px] border border-line bg-card p-7">
            <PilotRequestForm />
          </div>
        </div>
      </section>
    </>
  );
}
