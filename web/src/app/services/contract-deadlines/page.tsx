import type { Metadata } from "next";
import { ServicePage } from "@/components/service-page";

export const metadata: Metadata = {
  title: "Contract deadlines — Forwardly",
  description: "Forward a signed contract and get the last day to give notice in your calendar, checked against the clause.",
};

export default function ContractDeadlinesPage() {
  return (
    <ServicePage
      eyebrow="Contract deadlines"
      title={
        <>
          Never miss a <em className="text-seal">notice date.</em>
        </>
      }
      intro="Forward a signed contract. We find the term, the renewal and the notice period, work out the last day you can give notice, and put it in your calendar."
      steps={[
        { title: "Forward the contract.", text: "Email the signed PDF as it is. No login, no new tool." },
        {
          title: "We read the clauses.",
          text: "Term, renewal, notice period and extension options, with the termination clause checked word for word.",
        },
        {
          title: "Software sets the date.",
          text: "Plain code counts the months, moves the date off weekends and public holidays, and sends the invite.",
        },
      ]}
      example={{
        heading: "Service Agreement · Northwind Facilities",
        rows: [
          { label: "Term", value: "3 years from 1 Jan 2026" },
          { label: "Renewal", value: "12 months at a time, unless terminated" },
          { label: "Notice period", value: "3 months before the end of the term" },
          { label: "Last day to give notice", value: "Fri 29\u00a0Sep\u00a02028", highlighted: true },
          { label: "Source", value: "§4.2 Termination" },
        ],
        note: "A short summary and calendar invites. When the date falls on a weekend or holiday, it moves to the working day before. The companies in this example are made up.",
      }}
      limits={[
        "Reads PDFs with selectable text and plain text. Scanned contracts are not supported yet.",
        "Contracts in English and Swedish.",
        "Public holidays follow the Swedish calendar for now.",
        "When a clause is unclear, a person replies with what is unclear instead of guessing a date.",
        "It is not legal advice.",
      ]}
      closingTitle="Start with one contract."
    />
  );
}
