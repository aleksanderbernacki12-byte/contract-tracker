import type { ReactNode } from "react";

export type TextSection = { heading: string; body: ReactNode };

type TextPageProps = {
  eyebrow: string;
  title: ReactNode;
  intro: string;
  draft?: boolean;
  sections: readonly TextSection[];
};

export function Placeholder({ children }: { children: string }) {
  return <mark className="rounded bg-highlight/50 px-1 text-ink">[{children}]</mark>;
}

export function TextPage({ eyebrow, title, intro, draft = false, sections }: TextPageProps) {
  return (
    <>
      <section className="page-container py-20 md:py-28">
        <p className="font-mono text-[12px] uppercase tracking-[0.12em] text-ink-soft">{eyebrow}</p>
        <h1 className="mt-4 max-w-[14em] text-[clamp(40px,5.4vw,72px)] leading-[1.02]">{title}</h1>
        <p className="mt-6 max-w-[34em] text-lg text-ink-soft">{intro}</p>
        {draft && (
          <p className="mt-6 inline-block rounded-md bg-highlight/40 px-2.5 py-1 font-mono text-[11px] uppercase tracking-[0.12em] text-ink">
            Draft · to be confirmed before launch
          </p>
        )}
      </section>

      {sections.map((section) => (
        <section key={section.heading} className="border-t border-line">
          <div className="page-container grid gap-4 py-12 md:grid-cols-[0.8fr_1.2fr] md:gap-16 md:py-16">
            <h2 className="text-[clamp(24px,2.4vw,32px)] leading-[1.15]">{section.heading}</h2>
            <div className="max-w-[36em] text-[16px] text-ink-soft">{section.body}</div>
          </div>
        </section>
      ))}
    </>
  );
}
