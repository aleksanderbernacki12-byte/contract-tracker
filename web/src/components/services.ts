export type ServiceLink = {
  title: string;
  description: string;
  href: string | null;
  status: "available" | "coming-soon" | "later";
};

export const SERVICES: readonly ServiceLink[] = [
  { title: "Contract deadlines", description: "Notice dates in your calendar", href: "/services/contract-deadlines", status: "available" },
  { title: "Invoice check", description: "Charged more than agreed?", href: "/services/invoice-check", status: "available" },
  { title: "Revenue check", description: "Charging less than you could?", href: "/services/revenue-check", status: "coming-soon" },
  { title: "For consultancies", description: "Coming later", href: null, status: "later" },
];

export const PRIMARY_LINKS = [
  { label: "Security", href: "/security" },
  { label: "About", href: "/about" },
] as const;

export const FOOTER_LINKS = [
  { label: "Security", href: "/security" },
  { label: "Privacy", href: "/privacy" },
  { label: "Data processing", href: "/data-processing" },
  { label: "About", href: "/about" },
] as const;
