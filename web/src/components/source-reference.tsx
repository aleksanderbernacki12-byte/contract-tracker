"use client";

import { useEffect, useId, useRef, useState } from "react";
import type { SourceTrail } from "@/content/examples";
import { HighlightedText } from "./highlighted-text";

export function SourceReference({ trail }: { trail: SourceTrail }) {
  const [open, setOpen] = useState(false);
  const panelId = useId();
  const wrapperRef = useRef<HTMLSpanElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    function closeOnOutsidePointer(event: PointerEvent) {
      if (!wrapperRef.current?.contains(event.target as Node)) setOpen(false);
    }
    function closeOnEscape(event: KeyboardEvent) {
      if (event.key !== "Escape") return;
      setOpen(false);
      buttonRef.current?.focus();
    }
    document.addEventListener("pointerdown", closeOnOutsidePointer);
    document.addEventListener("keydown", closeOnEscape);
    return () => {
      document.removeEventListener("pointerdown", closeOnOutsidePointer);
      document.removeEventListener("keydown", closeOnEscape);
    };
  }, [open]);

  return (
    <span ref={wrapperRef} className="relative inline-block">
      <button
        ref={buttonRef}
        type="button"
        aria-expanded={open}
        aria-controls={panelId}
        aria-label={`Source: ${trail.reference} ${trail.heading}`}
        onClick={() => setOpen((wasOpen) => !wasOpen)}
        className="rounded bg-seal px-1.5 py-[3px] font-mono text-[11.5px] font-medium text-paper hover:bg-seal/85 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-seal"
      >
        {trail.reference}
      </button>
      <span
        id={panelId}
        role="region"
        aria-label={`Source ${trail.reference}`}
        hidden={!open}
        className="absolute left-0 top-full z-20 mt-2 block w-[min(320px,calc(100vw-48px))] rounded-xl bg-sheet p-4 text-left text-ink shadow-[0_30px_50px_-28px_rgba(0,0,0,0.45),0_0_0_1px_rgba(23,25,30,0.1)] md:left-full md:top-0 md:ml-3 md:mt-0"
      >
        <span className="block font-mono text-[10.5px] uppercase tracking-[0.12em] text-ink-soft">
          Source · {trail.reference} {trail.heading}
        </span>
        <q className="mt-1.5 block font-serif text-[15px] leading-[1.5] text-[#2b2e33]">
          <HighlightedText text={trail.quote} phrase={trail.phrase} />
        </q>
        <span className="mt-3 block border-t border-line pt-3 font-mono text-[12.5px] leading-[1.7] text-ink-soft">
          {trail.calculation.map((step) => (
            <span key={step} className="block">
              {step}
            </span>
          ))}
        </span>
        <span className="mt-2 block text-[14px] font-medium">{trail.conclusion}</span>
      </span>
    </span>
  );
}
