import type { Metadata } from "next";
import Link from "next/link";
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
              Forwardly is not yet a registered company. During the pilot, Aleksander Bernacki,{" "}
              <Placeholder>town</Placeholder>, Sweden, is responsible for the details you give us on this site.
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
          heading: "Why, and on what basis",
          body: (
            <>
              <p>
                We use your email and company name only to reply to your request and follow up on the pilot. Our basis
                is our legitimate interest in answering a request you sent us (GDPR Article 6(1)(f)).
              </p>
              <p className="mt-4">
                The documents you send belong to your company, and so do the names in them. Your company decides what
                is checked, and we handle the documents only on its behalf, under our{" "}
                <Link href="/data-processing" className="text-ink underline underline-offset-4">
                  data processing terms
                </Link>
                .
              </p>
            </>
          ),
        },
        {
          heading: "Who else handles it",
          body: (
            <p>
              Vercel hosts this site, and Neon stores pilot requests in Frankfurt. Anthropic reads your documents and
              the emails they arrive in to find dates and prices. Google Workspace stores the emails you send us. We
              keep working copies on our own computer. Anthropic and Vercel are based in the United States; each
              handles data under data processing terms that include the EU Standard Contractual Clauses.
            </p>
          ),
        },
        {
          heading: "How long we keep it",
          body: (
            <p>
              Documents are deleted 30 days after we reply. Your request is deleted 12 months after we were last in
              touch, or sooner if you ask.
            </p>
          ),
        },
        {
          heading: "Your rights",
          body: (
            <p>
              You can ask to see, correct or delete your data, or object to how we use it, by writing to{" "}
              <Placeholder>contact address</Placeholder>. You can also complain to the Swedish Authority for Privacy
              Protection (IMY).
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
