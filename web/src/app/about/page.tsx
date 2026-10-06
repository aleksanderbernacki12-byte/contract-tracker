import type { Metadata } from "next";
import Link from "next/link";
import { TextPage } from "@/components/text-page";

export const metadata: Metadata = {
  title: "About — Forwardly",
  description: "Forwardly reads the contracts and invoices a business already has and finds what they mean for its money.",
};

export default function AboutPage() {
  return (
    <TextPage
      eyebrow="About"
      title={
        <>
          The money <em className="text-seal">in your contracts.</em>
        </>
      }
      intro="Forwardly is a small, independent product built in Sweden. It reads the contracts and invoices a business already has and finds what they mean for its money: deadlines, overcharges and, soon, revenue left on the table."
      sections={[
        {
          heading: "Who it is for",
          body: (
            <p>
              Finance, legal and operations teams at companies of roughly 20 to 200 people, with more contracts than
              time to read them.
            </p>
          ),
        },
        {
          heading: "How we work",
          body: (
            <p>
              AI proposes. Software verifies. A person approves. Every figure is tied to the sentence it came from, and
              an unclear document goes to a person instead of a guess.
            </p>
          ),
        },
        {
          heading: "Where we are",
          body: (
            <>
              <p>
                We are testing Forwardly with a small number of companies in a free pilot. Forwardly is a working name.
              </p>
              <Link
                href="/free-check"
                className="mt-6 inline-block rounded-lg bg-ink px-5 py-3 text-[14.5px] font-medium text-paper hover:bg-ink/85"
              >
                Request a free check
              </Link>
            </>
          ),
        },
      ]}
    />
  );
}
