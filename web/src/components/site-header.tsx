import Link from "next/link";

const features = [
  { href: "/contract-deadlines", label: "Contract deadlines", note: "Free in the pilot" },
  { href: "/invoice-check", label: "Invoice check", note: "Free in the pilot" },
];

export function SiteHeader() {
  return (
    <header className="page-container flex w-full items-center justify-between py-5">
      <Link href="/" className="flex items-center gap-2.5 font-serif text-2xl font-medium">
        <span className="grid size-[26px] place-items-center rounded-[7px] bg-forest">
          <svg viewBox="0 0 16 16" className="size-[15px]" aria-hidden="true">
            <path
              d="M3 8h8M8 4.5L11.5 8 8 11.5"
              fill="none"
              stroke="#f7f4ee"
              strokeWidth="1.8"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </span>
        Forwardly
      </Link>

      <nav className="flex items-center gap-7 text-[14.5px] text-ink-soft">
        <div className="group relative hidden sm:block">
          <button type="button" className="flex items-center gap-1 hover:text-ink" aria-haspopup="true">
            Features <span aria-hidden="true">▾</span>
          </button>
          <div className="invisible absolute left-1/2 top-full z-10 w-64 -translate-x-1/2 pt-3 opacity-0 transition group-focus-within:visible group-focus-within:opacity-100 group-hover:visible group-hover:opacity-100">
            <ul className="rounded-xl border border-line bg-card p-2 shadow-[0_12px_32px_-18px_rgba(30,42,36,0.35)]">
              {features.map((feature) => (
                <li key={feature.href}>
                  <Link href={feature.href} className="block rounded-lg px-3 py-2 hover:bg-paper">
                    <span className="block font-medium text-ink">{feature.label}</span>
                    <span className="block text-[13px] text-ink-faint">{feature.note}</span>
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        </div>
        <Link href="/security" className="hidden hover:text-ink sm:block">
          Security
        </Link>
        <Link
          href="/#pilot"
          className="rounded-lg border border-line bg-card px-4 py-2.5 font-semibold text-ink"
        >
          Free check
        </Link>
      </nav>
    </header>
  );
}
