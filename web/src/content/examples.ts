export type Sentence = { text: string; keyPhrase?: string };

export type ContractClause = {
  reference: string;
  heading?: string;
  sentences: readonly Sentence[];
  nested?: boolean;
  isSource?: boolean;
};

export type DeadlineExample = {
  title: string;
  subtitle: string;
  counterparty: string;
  clauses: readonly ContractClause[];
  termStart: string;
  termMonths: number;
  noticeMonths: number;
  termEnd: string;
  noticeDayBeforeAdjustment: string;
  lastDayToGiveNotice: string;
  labels: {
    termStart: string;
    termEnd: string;
    lastDayToGiveNotice: string;
    calendarMonth: string;
    calendarDay: string;
    weekendNote: string;
  };
  source: { reference: string; heading: string; quote: string };
};

const NOTICE_SENTENCE: Sentence = {
  text: "The agreement renews for 12 months at a time unless terminated three months before the end of the term.",
  keyPhrase: "three months before the end of the term",
};

export const DEADLINE_EXAMPLE: DeadlineExample = {
  title: "Service Agreement",
  subtitle: "Northwind Facilities AB · signed Dec 2025 · page 2 of 5",
  counterparty: "Northwind",
  clauses: [
    {
      reference: "§3",
      heading: "Invoicing",
      sentences: [
        { text: "The Supplier invoices the monthly fee in advance." },
        { text: "Invoices are payable within 30 days." },
      ],
    },
    { reference: "§4", heading: "Term and termination", sentences: [] },
    {
      reference: "4.1",
      nested: true,
      sentences: [{ text: "The agreement enters into force when signed by both parties." }],
    },
    {
      reference: "4.2",
      nested: true,
      isSource: true,
      sentences: [
        {
          text: "The agreement runs for three years from 1 January 2026.",
          keyPhrase: "three years from 1 January 2026",
        },
        NOTICE_SENTENCE,
      ],
    },
    {
      reference: "4.3",
      nested: true,
      sentences: [
        { text: "Either party may terminate the agreement with immediate effect if the other party materially breaches it." },
      ],
    },
    {
      reference: "§5",
      heading: "Liability",
      sentences: [{ text: "Each party’s liability is limited to the fees paid in the twelve months before the claim." }],
    },
  ],
  termStart: "2026-01-01",
  termMonths: 36,
  noticeMonths: 3,
  termEnd: "2028-12-31",
  noticeDayBeforeAdjustment: "2028-09-30",
  lastDayToGiveNotice: "2028-09-29",
  labels: {
    termStart: "1 Jan 2026",
    termEnd: "31 Dec 2028",
    lastDayToGiveNotice: "Fri 29 Sep 2028",
    calendarMonth: "SEP",
    calendarDay: "29",
    weekendNote: "30 Sep 2028 is a Saturday, so the last day moves to Friday.",
  },
  source: { reference: "§4.2", heading: "Term and termination", quote: NOTICE_SENTENCE.text },
};

export function keyPhrasesOf(clauses: readonly ContractClause[]): string[] {
  return clauses.flatMap((clause) =>
    clause.sentences.flatMap((sentence) => (sentence.keyPhrase ? [sentence.keyPhrase] : [])),
  );
}
