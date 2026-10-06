import Link from "next/link";
import { FOOTER_LINKS } from "@/components/services";

export function SiteFooter() {
  return (
    <footer className="border-t border-line py-8 text-[13.5px] text-ink-faint">
      <div className="page-container flex flex-wrap items-center justify-between gap-4">
        <span>
          © 2026 Forwardly <span className="opacity-70">(working name)</span>
        </span>
        <nav aria-label="Footer" className="flex gap-6">
          {FOOTER_LINKS.map((link) => (
            <Link key={link.href} href={link.href} className="hover:text-ink">
              {link.label}
            </Link>
          ))}
        </nav>
      </div>
    </footer>
  );
}
