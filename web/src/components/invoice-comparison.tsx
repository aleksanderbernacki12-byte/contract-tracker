"use client";

import { useRef, useState, type KeyboardEvent } from "react";
import {
  INVOICE_COMPARISONS,
  formatAmount,
  type ComparisonContractLine,
  type ComparisonInvoiceLine,
  type InvoiceComparisonExample,
} from "@/content/examples";
import { HighlightedText } from "./highlighted-text";
import { SourceReference } from "./source-reference";
import { tabIndexAfterKey } from "./tab-navigation";

const SHEET_CLASS =
  "rounded-[3px] bg-sheet px-6 py-6 shadow-[0_24px_40px_-36px_rgba(23,25,30,0.3),0_0_0_1px_rgba(23,25,30,0.05)] flex flex-col gap-y-3 md:row-span-full md:grid md:grid-rows-subgrid";

export function InvoiceComparison() {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const tabRefs = useRef<(HTMLButtonElement | null)[]>([]);
  const selected = INVOICE_COMPARISONS[selectedIndex];

  function handleTabKey(event: KeyboardEvent<HTMLButtonElement>) {
    const nextIndex = tabIndexAfterKey(selectedIndex, event.key, INVOICE_COMPARISONS.length);
    if (nextIndex === null) return;
    event.preventDefault();
    setSelectedIndex(nextIndex);
    tabRefs.current[nextIndex]?.focus();
  }

  return (
    <section aria-labelledby="comparison-title" className="border-t border-line">
      <div className="page-container py-24 md:py-32">
        <h2 id="comparison-title" className="text-[clamp(34px,4.4vw,56px)] leading-[1.04]">
          Charged more than <em className="text-seal">you agreed?</em>
        </h2>
        <p className="mt-4 text-lg text-ink-soft">Pick an example. Every figure points back to the contract.</p>

        <div role="tablist" aria-label="Invoice examples" className="mt-10 flex flex-wrap gap-2">
          {INVOICE_COMPARISONS.map((example, index) => {
            const isSelected = index === selectedIndex;
            return (
              <button
                key={example.id}
                ref={(element) => {
                  tabRefs.current[index] = element;
                }}
                id={`comparison-tab-${example.id}`}
                type="button"
                role="tab"
                aria-selected={isSelected}
                aria-controls="comparison-panel"
                tabIndex={isSelected ? 0 : -1}
                onClick={() => setSelectedIndex(index)}
                onKeyDown={handleTabKey}
                className={`rounded-full border px-4 py-2 text-[14.5px] font-medium focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-seal ${
                  isSelected ? "border-ink bg-ink text-paper" : "border-line text-ink-soft hover:border-ink-faint hover:text-ink"
                }`}
              >
                {example.tabLabel}
              </button>
            );
          })}
        </div>

        <div
          id="comparison-panel"
          role="tabpanel"
          aria-labelledby={`comparison-tab-${selected.id}`}
          tabIndex={0}
          className="mt-8 focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-seal"
        >
          <div key={selected.id} className="animate-comparison-in motion-reduce:animate-none">
            <ComparisonSheets example={selected} />
            <ComparisonResult example={selected} />
          </div>
        </div>
      </div>
    </section>
  );
}

function ComparisonSheets({ example }: { example: InvoiceComparisonExample }) {
  return (
    <div
      className="flex flex-col gap-4 md:grid md:grid-cols-[1fr_56px_1fr] md:gap-0"
      style={{ gridTemplateRows: `repeat(${example.rows.length + 1}, auto)` }}
    >
      <article aria-label="Contract excerpt" className={`${SHEET_CLASS} md:col-start-1`}>
        <SheetHeader title={example.contract.title} subtitle={example.contract.subtitle} />
        {example.rows.map((row, index) => (
          <div key={index} className={row.contract ? "md:self-center" : "hidden md:block"}>
            {row.contract && <ContractLine line={row.contract} />}
          </div>
        ))}
      </article>
      <article aria-label="Invoice" className={`${SHEET_CLASS} md:col-start-3`}>
        <SheetHeader title={example.invoice.title} subtitle={example.invoice.subtitle} />
        {example.rows.map((row, index) => (
          <div key={index} className={row.invoice ? "md:self-center" : "hidden md:block"}>
            {row.invoice && <InvoiceLine line={row.invoice} flagged={index === example.reviewRow} />}
          </div>
        ))}
      </article>
      {example.linkedRow !== null && (
        <span
          aria-hidden="true"
          className="relative z-10 -mx-5 hidden items-center self-center md:col-start-2 md:flex"
          style={{ gridRow: example.linkedRow + 2 }}
        >
          <span className="size-[7px] flex-none rounded-full bg-seal" />
          <span className="h-[1.5px] flex-1 bg-seal" />
          <span className="size-[7px] flex-none rounded-full bg-seal" />
        </span>
      )}
    </div>
  );
}

function SheetHeader({ title, subtitle }: { title: string; subtitle: string }) {
  return (
    <div>
      <p className="font-serif text-[22px] tracking-[-0.01em]">{title}</p>
      <p className="mt-0.5 text-[11px] text-ink-faint">{subtitle}</p>
    </div>
  );
}

function ContractLine({ line }: { line: ComparisonContractLine }) {
  return (
    <p className="font-serif text-[15px] leading-[1.62] text-[#2b2e33]">
      <span className="mr-2 font-mono text-[11.5px] font-medium text-ink-faint">{line.reference}</span>
      <span className="font-medium">{line.heading}.</span> <HighlightedText text={line.text} phrase={line.highlight} />
    </p>
  );
}

function InvoiceLine({ line, flagged }: { line: ComparisonInvoiceLine; flagged: boolean }) {
  return (
    <div
      className={`-mx-2 flex items-baseline justify-between gap-4 rounded px-2 py-1 text-[14.5px] ${
        flagged ? "border border-dashed border-ink-faint" : "border border-transparent"
      }`}
    >
      <span className={line.highlighted ? "marker" : undefined}>{line.description}</span>
      <span className={`font-mono tabular-nums ${line.highlighted ? "marker" : ""}`}>{formatAmount(line.amount)}</span>
    </div>
  );
}

function ComparisonResult({ example }: { example: InvoiceComparisonExample }) {
  const { details, verdict, source } = example.result;
  return (
    <div className="mt-6 rounded-xl border border-line bg-card px-6 py-5">
      <p className="font-mono text-[10.5px] uppercase tracking-[0.12em] text-ink-faint">Example · made-up companies</p>
      {details.length > 0 && (
        <dl className="mt-3 grid max-w-md grid-cols-[1fr_auto] gap-x-6 gap-y-1 text-[14.5px] text-ink-soft">
          {details.map((detail) => (
            <div key={detail.label} className="contents">
              <dt>{detail.label}</dt>
              <dd className="text-right font-mono tabular-nums">SEK {formatAmount(detail.amount)}</dd>
            </div>
          ))}
        </dl>
      )}
      <p className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2">
        <span className="font-serif text-[26px] leading-tight">
          {verdict.label}
          {verdict.amount !== undefined && (
            <>
              {" "}
              <span className="marker">SEK {formatAmount(verdict.amount)}</span>
              {verdict.suffix && ` ${verdict.suffix}`}
            </>
          )}
        </span>
        {source && <SourceReference trail={source} />}
      </p>
      {verdict.explanation && <p className="mt-1 text-[15px] text-ink-soft">{verdict.explanation}</p>}
      <p className="mt-3 text-[12.5px] text-ink-faint">Amounts exclude VAT.</p>
    </div>
  );
}
