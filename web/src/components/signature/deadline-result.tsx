import type { CSSProperties } from "react";
import { DEADLINE_EXAMPLE } from "@/content/examples";
import { TIMELINE_GEOMETRY, TIMELINE_YEARS, timelineOffset } from "./sequence-timeline";

type LabelAlignment = "start" | "center" | "end";

const ALIGNMENT_CLASS: Record<LabelAlignment, string> = {
  start: "",
  center: "-translate-x-1/2",
  end: "-translate-x-full",
};

function percentOf(isoDay: string): string {
  return `${timelineOffset(isoDay) * 100}%`;
}

export function DeadlineResult({ settled }: { settled: boolean }) {
  const example = DEADLINE_EXAMPLE;
  const hidden: CSSProperties | undefined = settled ? undefined : { opacity: 0 };
  const barStart = timelineOffset(example.noticeDayBeforeAdjustment);
  const barEnd = timelineOffset(example.termEnd);

  return (
    <div>
      <div data-part="timeline" className="relative" style={{ height: TIMELINE_GEOMETRY.height }}>
        <div
          data-part="axis"
          className="absolute inset-x-0 h-0.5 origin-left bg-ink"
          style={{ top: TIMELINE_GEOMETRY.axisTop, transform: settled ? undefined : "scaleX(0)" }}
        />
        {TIMELINE_YEARS.map((year) => (
          <span
            key={year}
            data-part="tick"
            className="absolute -translate-x-1/2 font-mono text-[11px] text-ink-faint before:absolute before:-top-3 before:left-1/2 before:h-1.5 before:w-px before:bg-ink-faint before:content-['']"
            style={{ left: percentOf(`${year}-01-01`), top: TIMELINE_GEOMETRY.axisTop + 8, ...hidden }}
          >
            {year}
          </span>
        ))}
        <TimelineDot part="start-mark" isoDay={example.termStart} hidden={hidden} />
        <TimelineLabel
          part="start-mark"
          isoDay={example.termStart}
          top={12}
          alignment="start"
          caption="Start"
          value={example.labels.termStart}
          hidden={hidden}
        />
        <div
          data-part="notice-bar"
          className="absolute origin-right rounded-[2px] bg-highlight"
          style={{
            left: `${barStart * 100}%`,
            width: `${(barEnd - barStart) * 100}%`,
            top: TIMELINE_GEOMETRY.barTop,
            height: TIMELINE_GEOMETRY.barHeight,
            ...hidden,
          }}
        />
        <TimelineDot part="end-mark" isoDay={example.termEnd} hidden={hidden} />
        <TimelineLabel
          part="end-mark"
          isoDay={example.termEnd}
          top={84}
          alignment="center"
          caption="Term ends"
          value={example.labels.termEnd}
          hidden={hidden}
        />
        <div
          data-part="pin"
          className="absolute top-[30px] h-14 w-0.5 -translate-x-1/2 origin-bottom bg-seal before:absolute before:-left-1 before:-top-1 before:size-2.5 before:rounded-full before:bg-seal before:content-['']"
          style={{ left: percentOf(example.lastDayToGiveNotice), ...hidden }}
        />
        <TimelineLabel
          part="pin-label"
          isoDay={example.lastDayToGiveNotice}
          top={0}
          alignment="end"
          caption="Last day to give notice"
          value={example.labels.lastDayToGiveNotice}
          hidden={hidden}
        />
      </div>
      <p data-part="weekend-note" className="mt-1.5 text-[13px] text-ink-soft" style={hidden}>
        {example.labels.weekendNote}
      </p>
      <div
        data-part="card"
        className="mt-2.5 origin-[30%_0] overflow-hidden rounded-xl bg-sheet shadow-[0_40px_60px_-30px_rgba(0,0,0,0.4),0_0_0_1px_rgba(23,25,30,0.1)] min-[900px]:mt-[22px]"
        style={hidden}
      >
        <div className="flex items-center gap-3.5 px-[18px] py-4">
          <div className="w-[58px] flex-none overflow-hidden rounded-[10px] border border-line text-center">
            <span className="block bg-seal py-[3px] text-[10px] font-semibold tracking-[0.08em] text-paper">
              {example.labels.calendarMonth}
            </span>
            <span className="block pb-[3px] pt-px font-serif text-[27px]">{example.labels.calendarDay}</span>
          </div>
          <div>
            <p className="font-medium">Last day to give notice</p>
            <p className="text-[13px] text-ink-soft">
              {example.labels.lastDayToGiveNotice} · {example.title} · {example.counterparty}
            </p>
          </div>
        </div>
        <div className="border-t border-line px-[18px] pb-3.5 pt-3 text-[13px]">
          <p className="font-mono text-[10.5px] uppercase tracking-[0.12em] text-ink-soft">
            Source · {example.source.reference} {example.source.heading}
          </p>
          <q
            data-part="source-quote"
            className="mt-1 block border-l-[3px] border-highlight pl-2.5 font-serif text-sm leading-[1.45] text-[#2b2e33]"
          >
            {example.source.quote}
          </q>
        </div>
      </div>
    </div>
  );
}

function TimelineDot({ part, isoDay, hidden }: { part: string; isoDay: string; hidden: CSSProperties | undefined }) {
  return (
    <span
      data-part={part}
      className="absolute size-3 -translate-x-1/2 rounded-full border-2 border-ink bg-sheet"
      style={{ left: percentOf(isoDay), top: TIMELINE_GEOMETRY.axisTop - 5, ...hidden }}
    />
  );
}

type TimelineLabelProps = {
  part: string;
  isoDay: string;
  top: number;
  alignment: LabelAlignment;
  caption: string;
  value: string;
  hidden: CSSProperties | undefined;
};

function TimelineLabel({ part, isoDay, top, alignment, caption, value, hidden }: TimelineLabelProps) {
  return (
    <span
      data-part={part}
      className={`absolute whitespace-nowrap text-[12.5px] ${ALIGNMENT_CLASS[alignment]}`}
      style={{ left: percentOf(isoDay), top, ...hidden }}
    >
      <span className="block font-mono text-[10.5px] uppercase tracking-[0.08em] text-ink-faint">{caption}</span>
      <span className="font-medium">{value}</span>
    </span>
  );
}
