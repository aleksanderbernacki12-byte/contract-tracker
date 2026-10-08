"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useId, useRef, useState, type FocusEvent, type KeyboardEvent, type PointerEvent } from "react";
import { PRIMARY_LINKS, SERVICES, type ServiceLink } from "@/components/services";

export function SiteNavigation() {
  const [servicesOpen, setServicesOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const pathname = usePathname();
  const [previousPathname, setPreviousPathname] = useState(pathname);
  const servicesButtonRef = useRef<HTMLButtonElement>(null);
  const openedByHoverRef = useRef(false);
  const servicesMenuId = useId();
  const mobileMenuId = useId();

  if (pathname !== previousPathname) {
    setPreviousPathname(pathname);
    setServicesOpen(false);
    setMobileOpen(false);
  }

  function handleServicesPointerEnter(event: PointerEvent<HTMLDivElement>) {
    if (event.pointerType !== "mouse") return;
    openedByHoverRef.current = true;
    setServicesOpen(true);
  }

  function handleServicesPointerLeave(event: PointerEvent<HTMLDivElement>) {
    if (event.pointerType !== "mouse") return;
    openedByHoverRef.current = false;
    setServicesOpen(false);
  }

  function handleServicesButtonClick() {
    if (openedByHoverRef.current) {
      openedByHoverRef.current = false;
      return;
    }
    setServicesOpen((open) => !open);
  }

  function handleServicesKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key === "Escape") {
      setServicesOpen(false);
      servicesButtonRef.current?.focus();
    }
  }

  function handleServicesBlur(event: FocusEvent<HTMLDivElement>) {
    if (!event.currentTarget.contains(event.relatedTarget)) {
      setServicesOpen(false);
    }
  }

  return (
    <>
      <nav aria-label="Main" className="hidden items-center gap-8 text-[14.5px] text-ink-soft md:flex">
        <div
          className="relative"
          onPointerEnter={handleServicesPointerEnter}
          onPointerLeave={handleServicesPointerLeave}
          onKeyDown={handleServicesKeyDown}
          onBlur={handleServicesBlur}
        >
          <button
            ref={servicesButtonRef}
            type="button"
            aria-expanded={servicesOpen}
            aria-controls={servicesMenuId}
            onClick={handleServicesButtonClick}
            className="flex items-center gap-1 hover:text-ink"
          >
            Services
            <span aria-hidden="true" className={`text-xs transition-transform ${servicesOpen ? "rotate-180" : ""}`}>
              ▾
            </span>
          </button>
          <div id={servicesMenuId} hidden={!servicesOpen} className="absolute left-1/2 top-full w-[460px] -translate-x-1/2 pt-4">
            <ul className="grid grid-cols-2 gap-1 rounded-2xl border border-line bg-card p-2 shadow-[0_24px_50px_-28px_rgba(23,25,30,0.35)]">
              {SERVICES.map((service) => (
                <li key={service.title}>
                  <ServiceItem service={service} onNavigate={() => setServicesOpen(false)} />
                </li>
              ))}
            </ul>
          </div>
        </div>
        {PRIMARY_LINKS.map((link) => (
          <Link key={link.href} href={link.href} className="hover:text-ink">
            {link.label}
          </Link>
        ))}
      </nav>

      <div className="flex items-center gap-3">
        {/* Below 360px the logo, this button and Menu cannot share one line, so the button moves into the menu. */}
        <Link href="/free-check" onClick={() => setMobileOpen(false)} className="whitespace-nowrap rounded-lg bg-ink px-4 py-2.5 text-[14px] font-medium text-paper hover:bg-ink/85 max-[359px]:hidden">
          Free check
        </Link>
        <button
          type="button"
          aria-expanded={mobileOpen}
          aria-controls={mobileMenuId}
          onClick={() => setMobileOpen((open) => !open)}
          className="rounded-lg border border-line px-3 py-2.5 text-[14px] md:hidden"
        >
          {mobileOpen ? "Close" : "Menu"}
        </button>
      </div>

      <nav aria-label="Mobile" id={mobileMenuId} hidden={!mobileOpen} className="absolute inset-x-0 top-full border-b border-line bg-paper px-6 pb-6 md:hidden">
        <p className="pb-2 pt-4 font-mono text-[11px] uppercase tracking-[0.12em] text-ink-faint">Services</p>
        <ul className="grid gap-1">
          {SERVICES.map((service) => (
            <li key={service.title}>
              <ServiceItem service={service} onNavigate={() => setMobileOpen(false)} />
            </li>
          ))}
        </ul>
        <ul className="mt-4 grid gap-1 border-t border-line pt-4">
          {PRIMARY_LINKS.map((link) => (
            <li key={link.href}>
              <Link href={link.href} onClick={() => setMobileOpen(false)} className="block py-2 text-[15px]">
                {link.label}
              </Link>
            </li>
          ))}
        </ul>
        <Link
          href="/free-check"
          onClick={() => setMobileOpen(false)}
          className="mt-4 block rounded-lg bg-ink px-4 py-3 text-center text-[15px] font-medium text-paper hover:bg-ink/85 min-[360px]:hidden"
        >
          Request a free check
        </Link>
      </nav>
    </>
  );
}

function ServiceItem({ service, onNavigate }: { service: ServiceLink; onNavigate: () => void }) {
  const content = (
    <>
      <span className="flex items-center gap-2 font-medium text-ink">
        {service.title}
        {service.status === "coming-soon" && (
          <span className="rounded-full bg-highlight/40 px-2 py-0.5 text-[10.5px] font-medium">Coming soon</span>
        )}
      </span>
      <span className="block text-[13px] text-ink-soft">{service.description}</span>
    </>
  );

  if (service.href === null) {
    return <div className="rounded-xl px-3 py-2.5 opacity-60">{content}</div>;
  }

  return (
    <Link href={service.href} onClick={onNavigate} className="block rounded-xl px-3 py-2.5 hover:bg-paper">
      {content}
    </Link>
  );
}
