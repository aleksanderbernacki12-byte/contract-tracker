export type SequenceStep = { lead: string; emphasis: string | null; text: string };

export const SEQUENCE_STEPS: readonly SequenceStep[] = [
  { lead: "A contract, as it is.", emphasis: null, text: "Forward it by email. No login, no new tool." },
  {
    lead: "We find the clause ",
    emphasis: "that matters.",
    text: "Quoted word for word. The early-termination clause is not the one.",
  },
  {
    lead: "Software works out ",
    emphasis: "the date.",
    text: "Three months back from the end of the term. Weekends move to the working day before.",
  },
  { lead: "You get ", emphasis: "the day to act.", text: "In your calendar, with the clause it came from." },
];
