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

const AMOUNT_FORMAT = new Intl.NumberFormat("en-US");

export function formatAmount(amount: number): string {
  return AMOUNT_FORMAT.format(amount);
}

export const PRICE_CHECK = {
  monthlyFee: 4200,
  capPercent: 3,
  chargedIncreasePercent: 6.1,
  chargedAdjustment: 256,
  allowedAdjustment: 126,
  allowedAfterIndexation: 4326,
  charged: 4456,
  overcharge: 130,
} as const;

export const PERIOD_CHECK = {
  contractEnds: "2026-08-31",
  invoicePeriodStart: "2026-09-01",
  charged: 2450,
} as const;

export const REVIEW_CHECK = { windowCleaning: 900 } as const;

export type ComparisonContractLine = { reference: string; heading: string; text: string; highlight?: string };
export type ComparisonInvoiceLine = { description: string; amount: number; highlighted?: boolean };
export type ComparisonRow = { contract?: ComparisonContractLine; invoice?: ComparisonInvoiceLine };

export type SourceTrail = {
  reference: string;
  heading: string;
  quote: string;
  phrase: string;
  calculation: readonly string[];
  conclusion: string;
};

export type ComparisonVerdict = { label: string; amount?: number; suffix?: string; explanation?: string };

export type InvoiceComparisonExample = {
  id: "over-price" | "after-end" | "needs-review";
  tabLabel: string;
  contract: { title: string; subtitle: string };
  invoice: { title: string; subtitle: string };
  rows: readonly ComparisonRow[];
  linkedRow: number | null;
  reviewRow: number | null;
  result: {
    details: readonly { label: string; amount: number }[];
    verdict: ComparisonVerdict;
    source?: SourceTrail;
  };
};

const NORTHWIND_CONTRACT = { title: "Service Agreement", subtitle: "Northwind Facilities AB · signed Dec 2025" };
const NORTHWIND_INVOICE = { title: "Invoice 4471", subtitle: "Northwind Facilities · March 2026" };

const FEE_LINE: ComparisonContractLine = {
  reference: "§2",
  heading: "Fees",
  text: `The monthly fee is SEK ${formatAmount(PRICE_CHECK.monthlyFee)}, excluding VAT.`,
};

const PRICE_ADJUSTMENT_LINE: ComparisonContractLine = {
  reference: "§6",
  heading: "Price adjustment",
  text: `Prices may be adjusted once a year by CPI, capped at ${PRICE_CHECK.capPercent} % a year.`,
  highlight: `capped at ${PRICE_CHECK.capPercent} % a year`,
};

const CONTRACT_END_LINE: ComparisonContractLine = {
  reference: "§3",
  heading: "Term",
  text: "The agreement ends on 31 August 2026 without further notice.",
  highlight: "ends on 31 August 2026",
};

const FACILITY_SERVICES: ComparisonInvoiceLine = { description: "Facility services, March", amount: PRICE_CHECK.monthlyFee };

const overchargeConclusion = `Overcharge SEK ${formatAmount(PRICE_CHECK.overcharge)} a month`;
const outsidePeriodConclusion = `Billed outside the contract period: SEK ${formatAmount(PERIOD_CHECK.charged)}`;

export const PRICE_ADJUSTMENT_TRAIL: SourceTrail = {
  reference: PRICE_ADJUSTMENT_LINE.reference,
  heading: PRICE_ADJUSTMENT_LINE.heading,
  quote: PRICE_ADJUSTMENT_LINE.text,
  phrase: `capped at ${PRICE_CHECK.capPercent} % a year`,
  calculation: [
    `${formatAmount(PRICE_CHECK.monthlyFee)} × ${((100 + PRICE_CHECK.capPercent) / 100).toFixed(2)} = ${formatAmount(PRICE_CHECK.allowedAfterIndexation)}`,
    `${formatAmount(PRICE_CHECK.charged)} − ${formatAmount(PRICE_CHECK.allowedAfterIndexation)} = ${formatAmount(PRICE_CHECK.overcharge)}`,
  ],
  conclusion: overchargeConclusion,
};

export const INVOICE_COMPARISONS: readonly InvoiceComparisonExample[] = [
  {
    id: "over-price",
    tabLabel: "Over the agreed price",
    contract: NORTHWIND_CONTRACT,
    invoice: NORTHWIND_INVOICE,
    rows: [
      { contract: FEE_LINE, invoice: FACILITY_SERVICES },
      {
        contract: PRICE_ADJUSTMENT_LINE,
        invoice: {
          description: `Price adjustment +${PRICE_CHECK.chargedIncreasePercent} %`,
          amount: PRICE_CHECK.chargedAdjustment,
          highlighted: true,
        },
      },
    ],
    linkedRow: 1,
    reviewRow: null,
    result: {
      details: [
        { label: "Allowed after indexation", amount: PRICE_CHECK.allowedAfterIndexation },
        { label: "Charged", amount: PRICE_CHECK.charged },
      ],
      verdict: { label: "Overcharge", amount: PRICE_CHECK.overcharge, suffix: "a month" },
      source: PRICE_ADJUSTMENT_TRAIL,
    },
  },
  {
    id: "after-end",
    tabLabel: "Billed after the contract ended",
    contract: { title: "Security Agreement", subtitle: "Guardline Security AB" },
    invoice: { title: "Invoice 2290", subtitle: "Guardline Security · September 2026" },
    rows: [
      {
        contract: CONTRACT_END_LINE,
        invoice: { description: "Security patrol, September", amount: PERIOD_CHECK.charged, highlighted: true },
      },
    ],
    linkedRow: 0,
    reviewRow: null,
    result: {
      details: [],
      verdict: { label: "Billed outside the contract period:", amount: PERIOD_CHECK.charged },
      source: {
        reference: CONTRACT_END_LINE.reference,
        heading: CONTRACT_END_LINE.heading,
        quote: CONTRACT_END_LINE.text,
        phrase: "ends on 31 August 2026",
        calculation: ["Contract ends: 31 Aug 2026", "Invoice period: September 2026"],
        conclusion: outsidePeriodConclusion,
      },
    },
  },
  {
    id: "needs-review",
    tabLabel: "Needs review",
    contract: NORTHWIND_CONTRACT,
    invoice: NORTHWIND_INVOICE,
    rows: [
      { contract: FEE_LINE, invoice: FACILITY_SERVICES },
      { invoice: { description: "Window cleaning", amount: REVIEW_CHECK.windowCleaning } },
    ],
    linkedRow: null,
    reviewRow: 1,
    result: {
      details: [],
      verdict: {
        label: "Needs review",
        explanation: "No price for this line in the contract, so a person checks it instead of guessing.",
      },
    },
  },
];

const FEE_TRAIL: SourceTrail = {
  reference: FEE_LINE.reference,
  heading: FEE_LINE.heading,
  quote: FEE_LINE.text,
  phrase: `SEK ${formatAmount(PRICE_CHECK.monthlyFee)}`,
  calculation: [
    `Charged: ${formatAmount(PRICE_CHECK.monthlyFee)}`,
    `Contract allows: ${formatAmount(PRICE_CHECK.monthlyFee)}`,
  ],
  conclusion: "Verified",
};

export type ReportStatus = "verified" | "over" | "needs-review";

export type ReportLine = {
  description: string;
  charged: number;
  allowed: number | null;
  basis: string;
  source?: SourceTrail;
  status: ReportStatus;
  statusLabel: string;
};

export type CheckReport = {
  invoice: string;
  against: string;
  period: string;
  lines: readonly ReportLine[];
  signoff: string;
};

export const CHECK_REPORT: CheckReport = {
  invoice: `${NORTHWIND_INVOICE.title} · Northwind Facilities`,
  against: "Service Agreement, Dec 2025",
  period: "March 2026",
  lines: [
    {
      description: FACILITY_SERVICES.description,
      charged: PRICE_CHECK.monthlyFee,
      allowed: PRICE_CHECK.monthlyFee,
      basis: "Monthly fee",
      source: FEE_TRAIL,
      status: "verified",
      statusLabel: "Verified",
    },
    {
      description: `Price adjustment +${PRICE_CHECK.chargedIncreasePercent} %`,
      charged: PRICE_CHECK.chargedAdjustment,
      allowed: PRICE_CHECK.allowedAdjustment,
      basis: `CPI, capped at ${PRICE_CHECK.capPercent} %`,
      source: PRICE_ADJUSTMENT_TRAIL,
      status: "over",
      statusLabel: `Over by SEK ${formatAmount(PRICE_CHECK.overcharge)}`,
    },
    {
      description: "Window cleaning",
      charged: REVIEW_CHECK.windowCleaning,
      allowed: null,
      basis: "No price for this in the contract",
      status: "needs-review",
      statusLabel: "Needs review",
    },
  ],
  signoff:
    "The window cleaning line has no price in the contract, so we flagged it instead of guessing. Ask Northwind which agreement it falls under.",
};
