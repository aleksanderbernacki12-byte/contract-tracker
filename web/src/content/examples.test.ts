import { describe, expect, it } from "vitest";
import {
  CHECK_REPORT,
  DEADLINE_EXAMPLE,
  INVOICE_COMPARISONS,
  PERIOD_CHECK,
  PRICE_CHECK,
  formatAmount,
  keyPhrasesOf,
} from "./examples";

const WEEKDAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

function utcDate(isoDay: string): Date {
  return new Date(`${isoDay}T00:00:00Z`);
}

function isoDayOf(date: Date): string {
  return date.toISOString().slice(0, 10);
}

function addMonths(isoDay: string, months: number): string {
  const date = utcDate(isoDay);
  const target = new Date(Date.UTC(date.getUTCFullYear(), date.getUTCMonth() + months, 1));
  const lastDayOfMonth = new Date(Date.UTC(target.getUTCFullYear(), target.getUTCMonth() + 1, 0)).getUTCDate();
  target.setUTCDate(Math.min(date.getUTCDate(), lastDayOfMonth));
  return isoDayOf(target);
}

function addDays(isoDay: string, days: number): string {
  const date = utcDate(isoDay);
  date.setUTCDate(date.getUTCDate() + days);
  return isoDayOf(date);
}

function previousWorkingDay(isoDay: string): string {
  let day = isoDay;
  while ([0, 6].includes(utcDate(day).getUTCDay())) {
    day = addDays(day, -1);
  }
  return day;
}

function formatDay(isoDay: string): string {
  const date = utcDate(isoDay);
  return `${date.getUTCDate()} ${MONTHS[date.getUTCMonth()]} ${date.getUTCFullYear()}`;
}

describe("the deadline example", () => {
  const example = DEADLINE_EXAMPLE;

  it("ends the term the day before three years after the start", () => {
    expect(addDays(addMonths(example.termStart, example.termMonths), -1)).toBe(example.termEnd);
  });

  it("counts the notice period back from the end of the term onto a Saturday", () => {
    expect(addMonths(example.termEnd, -example.noticeMonths)).toBe(example.noticeDayBeforeAdjustment);
    expect(utcDate(example.noticeDayBeforeAdjustment).getUTCDay()).toBe(6);
  });

  it("moves the last day to the working day before", () => {
    expect(previousWorkingDay(example.noticeDayBeforeAdjustment)).toBe(example.lastDayToGiveNotice);
  });

  it("labels every date the way it is computed", () => {
    const lastDay = utcDate(example.lastDayToGiveNotice);
    expect(example.labels.termStart).toBe(formatDay(example.termStart));
    expect(example.labels.termEnd).toBe(formatDay(example.termEnd));
    expect(example.labels.lastDayToGiveNotice).toBe(
      `${WEEKDAYS[lastDay.getUTCDay()]} ${formatDay(example.lastDayToGiveNotice)}`,
    );
    expect(example.labels.calendarMonth).toBe(MONTHS[lastDay.getUTCMonth()].toUpperCase());
    expect(example.labels.calendarDay).toBe(String(lastDay.getUTCDate()));
    expect(example.labels.weekendNote.startsWith(`${formatDay(example.noticeDayBeforeAdjustment)} is a Saturday`)).toBe(
      true,
    );
  });

  it("quotes the source clause word for word", () => {
    const sourceClauses = example.clauses.filter((clause) => clause.isSource);
    expect(sourceClauses).toHaveLength(1);
    const [sourceClause] = sourceClauses;
    expect(example.source.reference).toBe(`§${sourceClause.reference}`);
    expect(sourceClause.sentences.map((sentence) => sentence.text)).toContain(example.source.quote);
  });

  it("takes each key phrase from inside its own sentence, term first", () => {
    for (const sentence of example.clauses.flatMap((clause) => clause.sentences)) {
      if (sentence.keyPhrase) {
        expect(sentence.text).toContain(sentence.keyPhrase);
      }
    }
    expect(keyPhrasesOf(example.clauses)).toEqual([
      "three years from 1 January 2026",
      "three months before the end of the term",
    ]);
  });
});

describe("the price check example", () => {
  const check = PRICE_CHECK;

  it("allows the monthly fee raised by the capped index", () => {
    expect(Math.round((check.monthlyFee * (100 + check.capPercent)) / 100)).toBe(check.allowedAfterIndexation);
    expect(Math.round((check.monthlyFee * check.capPercent) / 100)).toBe(check.allowedAdjustment);
  });

  it("charges the fee plus the uncapped increase", () => {
    expect(Math.round((check.monthlyFee * check.chargedIncreasePercent) / 100)).toBe(check.chargedAdjustment);
    expect(check.monthlyFee + check.chargedAdjustment).toBe(check.charged);
  });

  it("overcharges by the difference", () => {
    expect(check.charged - check.allowedAfterIndexation).toBe(check.overcharge);
    expect(check.chargedAdjustment - check.allowedAdjustment).toBe(check.overcharge);
  });
});

describe("the period check example", () => {
  it("bills a period that starts the day after the contract ends", () => {
    expect(addDays(PERIOD_CHECK.contractEnds, 1)).toBe(PERIOD_CHECK.invoicePeriodStart);
  });
});

describe("the invoice comparisons", () => {
  it("formats amounts with thousands separators", () => {
    expect(formatAmount(4200)).toBe("4,200");
    expect(formatAmount(130)).toBe("130");
  });

  it("has one tab per outcome", () => {
    expect(INVOICE_COMPARISONS.map((example) => example.id)).toEqual(["over-price", "after-end", "needs-review"]);
  });

  it("quotes every source word for word from its own excerpt", () => {
    for (const example of INVOICE_COMPARISONS) {
      const source = example.result.source;
      if (!source) continue;
      const excerptLines = example.rows.flatMap((row) => (row.contract ? [row.contract] : []));
      const quotedLine = excerptLines.find((line) => line.reference === source.reference);
      expect(quotedLine?.text).toBe(source.quote);
      expect(quotedLine?.heading).toBe(source.heading);
      expect(source.quote).toContain(source.phrase);
    }
  });

  it("highlights only phrases that are in the text", () => {
    for (const row of INVOICE_COMPARISONS.flatMap((example) => example.rows)) {
      if (row.contract?.highlight) {
        expect(row.contract.text).toContain(row.contract.highlight);
      }
    }
  });

  it("links or flags a row that exists, never both", () => {
    for (const example of INVOICE_COMPARISONS) {
      for (const index of [example.linkedRow, example.reviewRow]) {
        if (index !== null) {
          expect(example.rows[index]?.invoice).toBeDefined();
        }
      }
      expect(example.linkedRow === null || example.reviewRow === null).toBe(true);
    }
  });

  it("links a contract line to an invoice line on the same row", () => {
    for (const example of INVOICE_COMPARISONS) {
      if (example.linkedRow !== null) {
        expect(example.rows[example.linkedRow].contract).toBeDefined();
      }
    }
  });
});

describe("the check report", () => {
  const lines = CHECK_REPORT.lines;

  it("charges what invoice 4471 shows in the comparisons", () => {
    const invoiceLines = INVOICE_COMPARISONS.filter((example) => example.invoice.title === "Invoice 4471").flatMap(
      (example) => example.rows.flatMap((row) => (row.invoice ? [row.invoice] : [])),
    );
    for (const line of lines) {
      expect(invoiceLines).toContainEqual(expect.objectContaining({ description: line.description, amount: line.charged }));
    }
  });

  it("is over by exactly the overcharge", () => {
    const overLines = lines.filter((line) => line.status === "over");
    expect(overLines).toHaveLength(1);
    const [overLine] = overLines;
    expect(overLine.charged - (overLine.allowed ?? 0)).toBe(PRICE_CHECK.overcharge);
    expect(overLine.statusLabel).toBe(`Over by SEK ${formatAmount(PRICE_CHECK.overcharge)}`);
  });

  it("verifies only lines charged at what the contract allows", () => {
    for (const line of lines.filter((candidate) => candidate.status === "verified")) {
      expect(line.charged).toBe(line.allowed);
    }
  });

  it("sends exactly the unpriced lines to review", () => {
    for (const line of lines) {
      expect(line.allowed === null).toBe(line.status === "needs-review");
    }
  });

  it("quotes every report source word for word", () => {
    const contractLines = INVOICE_COMPARISONS.flatMap((example) =>
      example.rows.flatMap((row) => (row.contract ? [row.contract] : [])),
    );
    for (const line of lines) {
      if (!line.source) continue;
      expect(contractLines).toContainEqual(
        expect.objectContaining({ reference: line.source.reference, text: line.source.quote }),
      );
      expect(line.source.quote).toContain(line.source.phrase);
    }
  });
});
