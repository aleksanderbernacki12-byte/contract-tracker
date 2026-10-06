import type { Metadata } from "next";
import { Placeholder, TextPage } from "@/components/text-page";

export const metadata: Metadata = {
  title: "Security — Forwardly",
  description: "Who reads the documents you send Forwardly, how long we keep them, and what we do not have yet.",
};

export default function SecurityPage() {
  return (
    <TextPage
      eyebrow="Security"
      title={
        <>
          How we handle <em className="text-seal">your documents.</em>
        </>
      }
      intro="You send us contracts and invoices, so you should know exactly where they go. This page lists only what is true today."
      draft
      sections={[
        {
          heading: "Who reads them",
          body: (
            <p>
              Your documents are read by our AI provider, Anthropic, through its commercial API. Under Anthropic’s
              commercial terms, it does not use them to train its models, and it deletes them within 30 days unless they
              are flagged under its usage policy.
            </p>
          ),
        },
        {
          heading: "A person checks every answer",
          body: (
            <p>
              Software recomputes every date and amount from the sentence it came from. A person then reviews each
              answer before it is sent to you. Nothing reaches you automatically during the pilot.
            </p>
          ),
        },
        {
          heading: "How long we keep them",
          body: (
            <p>
              We delete your documents and our working copies 30 days after we reply. Ask us and we delete them
              sooner.
            </p>
          ),
        },
        {
          heading: "What we never do",
          body: <p>We do not sell your documents, and we do not use them for anything except your check.</p>,
        },
        {
          heading: "What we do not have yet",
          body: (
            <p>
              We have no security certifications, and documents arrive by ordinary email. If your documents need more
              than that, tell us before you send them.
            </p>
          ),
        },
        {
          heading: "Questions",
          body: (
            <p>
              Write to <Placeholder>contact address</Placeholder>.
            </p>
          ),
        },
      ]}
    />
  );
}
