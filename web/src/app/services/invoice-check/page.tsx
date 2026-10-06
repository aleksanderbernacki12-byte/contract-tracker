import type { Metadata } from "next";
import { ServicePage } from "@/components/service-page";

export const metadata: Metadata = {
  title: "Invoice check — Forwardly",
  description: "Forward an invoice and its contract. We check every price against what you signed and give you the exact amount when it is off.",
};

export default function InvoiceCheckPage() {
  return (
    <ServicePage
      eyebrow="Invoice check"
      title={
        <>
          Charged more than <em className="text-seal">you agreed?</em>
        </>
      }
      intro="Forward an invoice together with the contract behind it. We check every price against what you signed and tell you the exact amount when something is off."
      steps={[
        { title: "Forward both documents.", text: "The invoice and the contract it bills under, in one email." },
        {
          title: "We match each line.",
          text: "Every invoice line is tied to a price in the contract and the sentence it came from.",
        },
        {
          title: "Software does the maths.",
          text: "Plain code recomputes the allowed price, index increases and caps included, and compares it with what you were charged.",
        },
      ]}
      example={{
        heading: "Invoice 4471 · Northwind Facilities · March 2026",
        rows: [
          { label: "Agreed monthly fee", value: "SEK\u00a04,200" },
          { label: "Allowed after indexation, capped at 3\u00a0%", value: "SEK\u00a04,326" },
          { label: "Charged", value: "SEK\u00a04,456 (+6.1\u00a0%)" },
          { label: "Overcharge", value: "SEK\u00a0130 a month, excluding VAT", highlighted: true },
          { label: "Source", value: "Contract §6 Price adjustment" },
        ],
        note: "One line per deviation, with the amount and the clause. When everything matches, we say so. The companies in this example are made up.",
      }}
      limits={[
        "Checks prices, index increases and billing outside the contract period. Quantities, VAT, discounts and volume terms are not checked.",
        "Index clauses are checked against Swedish CPI only.",
        "Reads PDFs with selectable text and plain text. Scanned invoices and e-invoices are not supported yet.",
        "Partial periods and unclear price terms go to a person instead of being guessed.",
      ]}
      closingTitle="Send one invoice and its contract."
    />
  );
}
