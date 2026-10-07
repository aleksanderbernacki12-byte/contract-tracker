import { describe, expect, it } from "vitest";
import { DEADLINE_EXAMPLE, keyPhrasesOf } from "./examples";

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
