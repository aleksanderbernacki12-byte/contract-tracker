import { CHECK_REPORT, formatAmount, type ReportStatus } from "@/content/examples";
import { SourceReference } from "./source-reference";

const STATUS_CLASS: Record<ReportStatus, string> = {
  verified: "bg-seal/8 text-seal",
  over: "bg-highlight/55 text-ink",
  "needs-review": "text-ink-soft ring-1 ring-inset ring-ink/25",
};

const HEADER_CELL_CLASS = "pb-2.5 pr-2.5 pt-3.5 font-medium";
const BODY_CELL_CLASS = "pr-2.5 align-top md:py-4";

export function ExampleReport() {
  const report = CHECK_REPORT;
  return (
    <section id="example" aria-labelledby="example-title" className="scroll-mt-[72px]">
      <div className="page-container py-24 md:py-32">
        <div className="text-center">
          <h2 id="example-title" className="text-[clamp(34px,4.4vw,58px)] leading-[1.04]">
            What a <mark className="marker bg-transparent text-ink">checked answer</mark> looks like.
          </h2>
          <p className="mt-3 text-lg text-ink-soft">
            Every line traced to the contract. Anything unclear goes to a person.
          </p>
        </div>

        <article
          aria-label="Example check report"
          className="mx-auto mt-12 max-w-[980px] rounded-[3px] bg-sheet px-5 py-8 shadow-[0_30px_50px_-24px_rgba(0,0,0,0.28)] md:pb-9 md:pl-[88px] md:pr-12 md:pt-11"
        >
          <header className="flex flex-col gap-3 border-b-2 border-ink pb-[18px] md:flex-row md:items-start md:justify-between">
            <div>
              <p className="font-mono text-[11px] uppercase tracking-[0.12em] text-ink-soft">Check report</p>
              <p className="font-serif text-[28px] leading-tight">{report.invoice}</p>
            </div>
            <p className="text-[13px] text-ink-soft md:text-right">
              Against: {report.against}
              <br />
              Period: {report.period}
            </p>
          </header>

          <table className="mt-2 w-full border-collapse text-[14.5px] max-md:block">
            <thead className="max-md:sr-only">
              <tr className="text-left font-mono text-[11px] uppercase tracking-[0.12em] text-ink-faint">
                <th className={HEADER_CELL_CLASS}>Invoice line</th>
                <th className={HEADER_CELL_CLASS}>Charged</th>
                <th className={HEADER_CELL_CLASS}>Contract allows</th>
                <th className={HEADER_CELL_CLASS}>Status</th>
              </tr>
            </thead>
            <tbody className="max-md:block">
              {report.lines.map((line) => (
                <tr
                  key={line.description}
                  className="border-t border-line max-md:grid max-md:grid-cols-2 max-md:gap-x-4 max-md:gap-y-2 max-md:py-4"
                >
                  <td className={`${BODY_CELL_CLASS} max-md:col-span-2 max-md:font-medium`}>{line.description}</td>
                  <td className={`${BODY_CELL_CLASS} font-mono tabular-nums`}>
                    <span className="mr-1.5 font-sans text-ink-faint md:hidden">Charged</span>
                    {formatAmount(line.charged)}
                  </td>
                  <td className={`${BODY_CELL_CLASS} max-md:order-last max-md:col-span-2`}>
                    <span className="font-mono tabular-nums">
                      <span className="mr-1.5 font-sans text-ink-faint md:hidden">Contract allows</span>
                      {line.allowed === null ? "—" : formatAmount(line.allowed)}
                    </span>
                    <span className="mt-1 flex flex-wrap items-center gap-1.5 text-[12.5px] text-ink-faint">
                      {line.source && <SourceReference trail={line.source} />}
                      {line.basis}
                    </span>
                  </td>
                  <td className={BODY_CELL_CLASS}>
                    <span
                      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-[9px] py-1 text-xs font-medium before:size-[7px] before:rounded-full before:bg-current before:content-[''] ${STATUS_CLASS[line.status]}`}
                    >
                      {line.statusLabel}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          <footer className="mt-6 flex flex-col gap-6 border-t border-dashed border-ink/25 pt-5 text-sm text-ink-soft md:flex-row md:items-center md:justify-between md:gap-8">
            <p>
              <b className="font-medium text-ink">Reviewed before sending.</b> {report.signoff}
            </p>
            <div
              role="img"
              aria-label="Checked: every figure verified"
              className="grid size-[82px] flex-none -rotate-10 place-items-center rounded-full border-2 border-seal text-center text-seal"
            >
              <span>
                <span className="block font-serif text-[13px] font-medium tracking-[0.08em]">CHECKED</span>
                <span className="block font-mono text-[6.5px] tracking-[0.14em]">
                  EVERY FIGURE
                  <br />
                  VERIFIED
                </span>
              </span>
            </div>
          </footer>
          <p className="mt-5 font-mono text-[10.5px] uppercase tracking-[0.12em] text-ink-faint">
            Example · made-up companies
          </p>
        </article>
      </div>
    </section>
  );
}
