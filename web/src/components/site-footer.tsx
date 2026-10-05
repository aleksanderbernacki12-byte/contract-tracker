import Link from "next/link";

export function SiteFooter() {
  return (
    <footer className="border-t border-line pb-10 pt-7 text-[13.5px] text-ink-faint">
      <div className="page-container flex flex-wrap justify-between gap-4">
        <span>
          © 2026 Forwardly <span className="opacity-70">(working name)</span>
        </span>
        <nav className="flex gap-6">
          <Link href="/security" className="hover:text-ink">
            Security
          </Link>
          <Link href="/privacy" className="hover:text-ink">
            Privacy
          </Link>
        </nav>
      </div>
    </footer>
  );
}
