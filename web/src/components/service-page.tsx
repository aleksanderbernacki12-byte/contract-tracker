import Link from "next/link";
import type { ReactNode } from "react";

export type ServiceStep = { title: string; text: string };
export type ExampleRow = { label: string; value: string; highlighted?: boolean };

type ServicePageProps = {
  eyebrow: string;
  title: ReactNode;
  intro: string;
  steps: readonly ServiceStep[];
  example: { heading: string; rows: readonly ExampleRow[]; note: string };
  limits: readonly string[];
  closingTitle: string;
};

const sectionTitleClass = "text-[clamp(28px,3vw,40px)] leading-[1.1]";

export function ServicePage({ eyebrow, title, intro, steps, example, limits, closingTitle }: ServicePageProps) {
  return (
    <>
      <section className="page-container py-20 md:py-28">
        <p className="font-mono text-[12px] uppercase tracking-[0.12em] text-ink-soft">{eyebrow}</p>
        <h1 className="mt-4 max-w-[14em] text-[clamp(40px,5.4vw,72px)] leading-[1.02]">{title}</h1>
        <p className="mt-6 max-w-[34em] text-lg text-ink-soft">{intro}</p>
      </section>

      <section aria-labelledby="how-it-works" className="border-t border-line">
        <div className="page-container py-20 md:py-24">
          <h2 id="how-it-works" className={sectionTitleClass}>
            How it works
          </h2>
          <ol className="mt-10 grid gap-10 md:grid-cols-3 md:gap-12">
            {steps.map((step, index) => (
              <li key={step.title} className="border-t border-ink/15 pt-5">
                <p className="font-mono text-[12px] tracking-[0.12em] text-ink-soft">
                  0{index + 1} / 0{steps.length}
                </p>
                <h3 className="mt-3 font-serif text-2xl font-light">{step.title}</h3>
                <p className="mt-2 text-[15.5px] text-ink-soft">{step.text}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section aria-labelledby="what-you-get" className="border-t border-line">
        <div className="page-container grid gap-10 py-20 md:grid-cols-[0.8fr_1.2fr] md:gap-16 md:py-24">
          <div>
            <h2 id="what-you-get" className={sectionTitleClass}>
              What you get back
            </h2>
            <p className="mt-4 max-w-[24em] text-ink-soft">{example.note}</p>
          </div>
          <figure className="rounded-2xl border border-line bg-card p-6 md:p-8">
            <figcaption className="font-mono text-[11px] uppercase tracking-[0.12em] text-ink-faint">
              Example reply
            </figcaption>
            <p className="mt-3 font-serif text-xl">{example.heading}</p>
            <dl className="mt-5 divide-y divide-line text-[15px]">
              {example.rows.map((row) => (
                <div key={row.label} className="flex flex-wrap justify-between gap-x-6 gap-y-1 py-3">
                  <dt className="text-ink-soft">{row.label}</dt>
                  <dd>
                    {row.highlighted ? (
                      <span className="box-decoration-clone bg-[linear-gradient(transparent_58%,var(--color-highlight)_58%)] px-1 font-medium">
                        {row.value}
                      </span>
                    ) : (
                      row.value
                    )}
                  </dd>
                </div>
              ))}
            </dl>
          </figure>
        </div>
      </section>

      <section aria-labelledby="where-it-stops" className="border-t border-line">
        <div className="page-container grid gap-10 py-20 md:grid-cols-[0.8fr_1.2fr] md:gap-16 md:py-24">
          <h2 id="where-it-stops" className={sectionTitleClass}>
            Where it stops
          </h2>
          <ul className="grid gap-3 text-[15.5px] text-ink-soft">
            {limits.map((limit) => (
              <li key={limit} className="border-l-2 border-line pl-3">
                {limit}
              </li>
            ))}
          </ul>
        </div>
      </section>

      <section className="border-t border-line">
        <div className="page-container py-24 text-center md:py-32">
          <h2 className="text-[clamp(32px,4vw,52px)] leading-[1.05]">{closingTitle}</h2>
          <p className="mt-4 text-lg text-ink-soft">Free during the pilot. A personal reply within two working days.</p>
          <Link
            href="/free-check"
            className="mt-8 inline-block rounded-lg bg-ink px-6 py-3.5 text-[15px] font-medium text-paper hover:bg-ink/85"
          >
            Request a free check
          </Link>
        </div>
      </section>
    </>
  );
}
