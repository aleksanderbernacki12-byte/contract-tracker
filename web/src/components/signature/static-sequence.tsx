"use client";

import { useEffect, useRef } from "react";
import { ContractSheet } from "./contract-sheet";
import { DeadlineResult } from "./deadline-result";
import { HeroCopy } from "./hero-copy";
import { SEQUENCE_STEPS } from "./sequence-steps";
import { layoutFor } from "./sequence-timeline";
import { collectWireParts, drawWire } from "./sequence-wire";
import { WireOverlay } from "./wire-overlay";

const STATIC_TITLE_ID = "static-hero-title";

export function StaticSequence() {
  const figureRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const figure = figureRef.current;
    if (!figure) {
      return;
    }
    const wire = collectWireParts(figure);
    let active = true;

    function draw() {
      if (figure) {
        drawWire(figure, wire, layoutFor(window.innerWidth), 1);
      }
    }

    async function drawAfterFontsLoad() {
      await document.fonts.ready;
      if (active) {
        draw();
      }
    }

    draw();
    void drawAfterFontsLoad();
    window.addEventListener("resize", draw);
    return () => {
      active = false;
      window.removeEventListener("resize", draw);
    };
  }, []);

  return (
    <section aria-labelledby={STATIC_TITLE_ID} className="page-container py-16 min-[900px]:py-24">
      <div className="max-w-[640px]">
        <HeroCopy titleId={STATIC_TITLE_ID} />
      </div>
      <ol className="mt-14 grid grid-cols-2 gap-6 min-[900px]:grid-cols-4">
        {SEQUENCE_STEPS.map((step, index) => (
          <li key={step.lead}>
            <p className="font-mono text-xs tracking-[0.12em] text-ink-soft">0{index + 1}</p>
            <p className="mt-1 font-serif text-[22px] font-light leading-tight">
              {step.lead}
              {step.emphasis}
            </p>
            <p className="mt-1 text-[14.5px] text-ink-soft">{step.text}</p>
          </li>
        ))}
      </ol>
      <div ref={figureRef} className="relative mt-16 grid items-center gap-12 min-[900px]:grid-cols-2 min-[900px]:gap-20">
        <div className="mx-auto w-full max-w-[480px]">
          <ContractSheet settled />
        </div>
        <div className="pl-6 min-[900px]:pl-0">
          <DeadlineResult settled />
        </div>
        <WireOverlay />
      </div>
    </section>
  );
}
