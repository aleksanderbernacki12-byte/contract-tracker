import type { Metadata } from "next";
import { Placeholder, TextPage } from "@/components/text-page";

export const metadata: Metadata = {
  title: "Data processing terms — Forwardly",
  description: "How Forwardly handles the documents your company sends during the pilot, on your company’s behalf.",
};

export default function DataProcessingPage() {
  return (
    <TextPage
      eyebrow="Data processing terms"
      title={
        <>
          Your documents, <em className="text-seal">your instructions.</em>
        </>
      }
      intro="These terms apply when your company sends us documents during the pilot. By sending them, your company accepts these terms."
      draft
      sections={[
        {
          heading: "Roles",
          body: (
            <p>
              Your company is the controller of the personal data in the documents it sends. Forwardly, run by
              Aleksander Bernacki during the pilot, is its processor under GDPR Article 28.
            </p>
          ),
        },
        {
          heading: "What we process",
          body: (
            <p>
              Contracts, invoices and the emails they arrive in. They may contain names, job titles, email addresses
              and phone numbers of your staff, suppliers and customers. We process them only to run the check you
              asked for and send you the answer.
            </p>
          ),
        },
        {
          heading: "Your instructions",
          body: (
            <p>
              Sending a document is your instruction to check it. We do nothing else with it. If an instruction would
              break data protection law, we tell you.
            </p>
          ),
        },
        {
          heading: "Confidentiality and security",
          body: (
            <p>
              Only Aleksander Bernacki handles your documents, under a duty of confidentiality. Documents stay in the
              mailbox, the encrypted computer that runs the check and our providers’ systems listed below.
            </p>
          ),
        },
        {
          heading: "Sub-processors",
          body: (
            <p>
              Anthropic (United States) reads documents through its commercial API. Google Workspace stores the emails.
              Both act under data processing terms that include the EU Standard Contractual Clauses. We tell you before
              adding or replacing one, and you can object by stopping the pilot.
            </p>
          ),
        },
        {
          heading: "Helping you",
          body: (
            <p>
              We help you answer requests from the people named in your documents, and with your own security and
              impact assessments. We tell you without undue delay if we become aware of a breach affecting your data.
            </p>
          ),
        },
        {
          heading: "Deletion",
          body: (
            <p>
              We delete your documents, the emails and our working copies 30 days after we reply, or sooner if you ask.
              We keep nothing once the pilot ends.
            </p>
          ),
        },
        {
          heading: "Showing compliance",
          body: (
            <p>
              We give you the information you need to check that we keep to these terms. Write to{" "}
              <Placeholder>contact address</Placeholder>.
            </p>
          ),
        },
      ]}
    />
  );
}
