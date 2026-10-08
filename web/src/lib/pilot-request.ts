export const CHECK_OPTIONS = [
  { value: "contract-deadlines", label: "Contract deadlines" },
  { value: "invoice-check", label: "Invoice against contract" },
  { value: "revenue-check", label: "Revenue check (coming soon): I’m interested" },
] as const;

export type CheckValue = (typeof CHECK_OPTIONS)[number]["value"];

export type PilotRequest = { email: string; company: string; checks: CheckValue[] };

const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
const MAX_EMAIL_LENGTH = 254;
const MAX_COMPANY_LENGTH = 200;

function isCheckValue(value: string): value is CheckValue {
  return CHECK_OPTIONS.some((option) => option.value === value);
}

export function parsePilotRequest(formData: FormData): { ok: true; request: PilotRequest } | { ok: false } {
  const email = String(formData.get("email") ?? "").trim().toLowerCase();
  const company = String(formData.get("company") ?? "").trim();
  const submittedChecks = [...new Set(formData.getAll("checks").map(String))];
  const checks = submittedChecks.filter(isCheckValue);

  const valid =
    email.length <= MAX_EMAIL_LENGTH &&
    EMAIL_PATTERN.test(email) &&
    company.length > 0 &&
    company.length <= MAX_COMPANY_LENGTH &&
    checks.length > 0 &&
    checks.length === submittedChecks.length;
  return valid ? { ok: true, request: { email, company, checks } } : { ok: false };
}
