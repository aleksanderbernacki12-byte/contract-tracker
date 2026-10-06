import type { Metadata } from "next";
import { Placeholder, TextPage } from "@/components/text-page";

export const metadata: Metadata = {
  title: "Privacy — Forwardly",
  description: "What Forwardly collects during the pilot, why, who else handles it and how to have it removed.",
};

export default function PrivacyPage() {
  return (
    <TextPage
      eyebrow="Privacy"
      title={
        <>
          Your data, <em className="text-seal">briefly.</em>
        </>
      }
      intro="What we collect, why we collect it, and how to have it removed."
      draft
      sections={[
        {
          heading: "Who is responsible",
          body: (
            <p>
              Forwardly is not yet a registered company. During the pilot, the person responsible for your data is{" "}
              <Placeholder>name and address</Placeholder>.
            </p>
          ),
        },
        {
          heading: "What we collect",
          body: (
            <p>
              Your work email and company name when you request a free check. The documents you send us, and the
              emails they arrive in.
            </p>
          ),
        },
        {
          heading: "Why",
          body: <p>Only to reply to your request and to run the check you asked for.</p>,
        },
        {
          heading: "Who else handles it",
          body: (
            <p>
              Anthropic, based in the United States, reads your documents and the emails they arrive in to find dates
              and prices. Google stores the emails you send us, and we keep working copies on our own computer.
            </p>
          ),
        },
        {
          heading: "How long we keep it",
          body: (
            <p>
              Documents are deleted 30 days after we reply. Your request is kept until the pilot ends, unless you ask
              us to delete it sooner.
            </p>
          ),
        },
        {
          heading: "Your rights",
          body: (
            <p>
              You can ask to see, correct or delete your data by writing to <Placeholder>contact address</Placeholder>.
              You can also complain to the Swedish Authority for Privacy Protection (IMY).
            </p>
          ),
        },
        {
          heading: "Cookies",
          body: <p>This site sets no cookies and uses no analytics.</p>,
        },
      ]}
    />
  );
}
