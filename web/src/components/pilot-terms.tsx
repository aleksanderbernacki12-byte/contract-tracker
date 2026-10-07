const TERMS = [
  { label: "Price", value: "Free", text: "During the pilot." },
  { label: "Reply", value: "2 working days", text: "A personal answer by email." },
  { label: "Setup", value: "None", text: "No login, no new tool. Forward an email." },
  { label: "Retention", value: "30 days", text: "Then we delete your documents." },
] as const;

const TERM_BORDER_CLASS = [
  "",
  "border-l border-line pl-6",
  "border-line max-md:border-t md:border-l md:pl-6",
  "border-l border-line pl-6 max-md:border-t",
] as const;

export function PilotTerms() {
  return (
    <section aria-label="Pilot terms" className="page-container pt-24">
      <dl className="grid grid-cols-2 border-y border-line md:grid-cols-4">
        {TERMS.map((term, index) => (
          <div key={term.label} className={`py-7 pr-6 ${TERM_BORDER_CLASS[index]}`}>
            <dt className="font-mono text-xs uppercase tracking-[0.12em] text-ink-soft">{term.label}</dt>
            <dd>
              <span className="mb-1 mt-1.5 block font-serif text-[28px] font-light leading-tight tracking-[-0.02em] md:text-[34px]">
                {term.value}
              </span>
              <span className="text-[14.5px] text-ink-soft">{term.text}</span>
            </dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
