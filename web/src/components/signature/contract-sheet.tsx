import { Fragment } from "react";
import { DEADLINE_EXAMPLE, type ContractClause, type Sentence } from "@/content/examples";
import { BACK_SHEETS, backSheetTransform } from "./sequence-timeline";

const HIGHLIGHT_IMAGE = "linear-gradient(rgba(242, 201, 76, 0.8), rgba(242, 201, 76, 0.8))";
const DIMMED_OPACITY = 0.32;
const CLAUSE_NUMBER_CLASS = "absolute -left-[46px] top-0.5 font-mono text-[11.5px] font-medium text-ink-faint";

export function ContractSheet({ settled }: { settled: boolean }) {
  return (
    <div className="relative [transform-style:preserve-3d]">
      {!settled &&
        BACK_SHEETS.map((sheet) => (
          <div
            key={sheet.title}
            data-part="back-sheet"
            aria-hidden="true"
            className="absolute inset-0 rounded-[3px] bg-sheet shadow-[0_30px_50px_-28px_rgba(0,0,0,0.3)]"
            style={{ transform: backSheetTransform(sheet, 0) }}
          >
            <span className="absolute left-[30px] top-[26px] font-serif text-lg text-[#8a8c88]">{sheet.title}</span>
          </div>
        ))}
      <article
        data-part="sheet"
        aria-label="Example contract"
        className="relative rounded-[3px] bg-sheet pb-9 pl-[74px] pr-10 pt-[34px] shadow-[0_24px_40px_-36px_rgba(23,25,30,0.3),0_0_0_1px_rgba(23,25,30,0.05)]"
      >
        <p className="font-serif text-[25px] tracking-[-0.01em]">{DEADLINE_EXAMPLE.title}</p>
        <p className="mb-[18px] mt-0.5 text-[11px] text-ink-faint">{DEADLINE_EXAMPLE.subtitle}</p>
        {DEADLINE_EXAMPLE.clauses.map((clause) => (
          <Clause key={clause.reference} clause={clause} settled={settled} />
        ))}
      </article>
    </div>
  );
}

function Clause({ clause, settled }: { clause: ContractClause; settled: boolean }) {
  return (
    <div
      data-part={clause.isSource ? undefined : "dimmed"}
      className={`relative font-serif text-[15px] leading-[1.62] text-[#2b2e33] ${clause.nested ? "mt-1.5" : "mt-3"}`}
      style={settled && !clause.isSource ? { opacity: DIMMED_OPACITY } : undefined}
    >
      {clause.isSource ? (
        <>
          <span data-part="source-number" className={CLAUSE_NUMBER_CLASS} style={settled ? { opacity: 0 } : undefined}>
            {clause.reference}
          </span>
          <span
            data-part="source-badge"
            className="absolute -left-[58px] -top-0.5 rounded bg-seal px-1.5 py-[3px] font-mono text-[11.5px] font-medium text-paper"
            style={{ opacity: settled ? 1 : 0 }}
          >
            §{clause.reference}
          </span>
        </>
      ) : (
        <span className={CLAUSE_NUMBER_CLASS}>{clause.reference}</span>
      )}
      {clause.heading && <p className="mb-0.5 font-sans text-[13px] font-medium text-ink">{clause.heading}</p>}
      {clause.sentences.map((sentence, index) => (
        <Fragment key={sentence.text}>
          {index > 0 && " "}
          <SentenceText sentence={sentence} settled={settled} />
        </Fragment>
      ))}
    </div>
  );
}

function SentenceText({ sentence, settled }: { sentence: Sentence; settled: boolean }) {
  if (!sentence.keyPhrase) {
    return <>{sentence.text}</>;
  }
  const [before, after] = sentence.text.split(sentence.keyPhrase);
  return (
    <span
      data-part="highlight"
      className="bg-no-repeat"
      style={{ backgroundImage: HIGHLIGHT_IMAGE, backgroundSize: settled ? "100% 100%" : "0% 100%" }}
    >
      {before}
      <span data-part="key-phrase">{sentence.keyPhrase}</span>
      {after}
    </span>
  );
}
