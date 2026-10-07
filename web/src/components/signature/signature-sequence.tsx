"use client";

import Link from "next/link";
import { useEffect, useRef, useSyncExternalStore } from "react";
import { DEADLINE_EXAMPLE, keyPhrasesOf } from "@/content/examples";
import { applyFrame, collectSequenceParts } from "./apply-frame";
import { ContractSheet } from "./contract-sheet";
import { DeadlineResult } from "./deadline-result";
import { HeroCopy } from "./hero-copy";
import { SEQUENCE_STEPS } from "./sequence-steps";
import { SETTLE_THRESHOLD, SMOOTHING, STATIC_SEQUENCE_QUERY, clamp01 } from "./sequence-timeline";
import { StaticSequence } from "./static-sequence";
import { WireOverlay } from "./wire-overlay";

const HEADER_HEIGHT = 72;
const ANIMATED_TITLE_ID = "hero-title";

function subscribeToStaticSequenceQuery(onChange: () => void): () => void {
  const query = window.matchMedia(STATIC_SEQUENCE_QUERY);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

type SequenceMode = "unknown" | "static" | "animated";

function clientSequenceMode(): SequenceMode {
  return window.matchMedia(STATIC_SEQUENCE_QUERY).matches ? "static" : "animated";
}

function serverSequenceMode(): SequenceMode {
  return "unknown";
}

// The server cannot evaluate the media query, so it renders both variants and CSS shows the right one before
// hydration. The slots stay in place afterwards so the visible variant keeps its DOM when the other one unmounts.
export function SignatureSequence() {
  const mode = useSyncExternalStore(subscribeToStaticSequenceQuery, clientSequenceMode, serverSequenceMode);
  return (
    <>
      <div className={mode === "unknown" ? "static-sequence-only" : undefined}>
        {mode !== "animated" && <StaticSequence />}
      </div>
      <div className={mode === "unknown" ? "animated-sequence-only" : undefined}>
        {mode !== "static" && <AnimatedSequence />}
      </div>
    </>
  );
}

function AnimatedSequence() {
  const trackRef = useRef<HTMLElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const track = trackRef.current;
    const stage = stageRef.current;
    if (!track || !stage) {
      return;
    }
    const parts = collectSequenceParts(stage);
    let target = 0;
    let current = 0;
    let frameRequest = 0;
    let active = true;

    function readScroll() {
      if (!track) {
        return;
      }
      const scrollable = track.offsetHeight - (window.innerHeight - HEADER_HEIGHT);
      target = scrollable > 0 ? clamp01((HEADER_HEIGHT - track.getBoundingClientRect().top) / scrollable) : 0;
    }

    function render() {
      if (stage) {
        applyFrame(stage, parts, current);
      }
    }

    // The loop stops once the sequence has settled, so nothing runs while the stage is off screen.
    function step() {
      current += (target - current) * SMOOTHING;
      if (Math.abs(target - current) < SETTLE_THRESHOLD) {
        current = target;
      }
      render();
      frameRequest = current === target ? 0 : requestAnimationFrame(step);
    }

    function handleScroll() {
      readScroll();
      if (frameRequest === 0 && target !== current) {
        frameRequest = requestAnimationFrame(step);
      }
    }

    function handleResize() {
      readScroll();
      current = target;
      render();
    }

    async function renderAfterFontsLoad() {
      await document.fonts.ready;
      if (active) {
        render();
      }
    }

    readScroll();
    current = target;
    render();
    void renderAfterFontsLoad();
    window.addEventListener("scroll", handleScroll, { passive: true });
    window.addEventListener("resize", handleResize);
    return () => {
      active = false;
      cancelAnimationFrame(frameRequest);
      window.removeEventListener("scroll", handleScroll);
      window.removeEventListener("resize", handleResize);
    };
  }, []);

  return (
    <section ref={trackRef} aria-labelledby={ANIMATED_TITLE_ID} className="relative h-[300vh] min-[900px]:h-[340vh]">
      <div
        ref={stageRef}
        className="sticky top-[72px] h-[calc(100svh-72px)] overflow-hidden [perspective:1600px]"
      >
        <div
          data-part="hero"
          className="absolute inset-x-5 top-[6vh] z-10 min-[900px]:inset-x-auto min-[900px]:left-[max(20px,calc((100vw-1180px)/2+24px))] min-[900px]:top-1/2 min-[900px]:w-[min(520px,42vw)] min-[900px]:-translate-y-1/2"
        >
          <HeroCopy titleId={ANIMATED_TITLE_ID} />
        </div>
        <SequenceCaptions />
        <ol className="sr-only">
          {SEQUENCE_STEPS.map((step) => (
            <li key={step.lead}>
              {step.lead}
              {step.emphasis} {step.text}
            </li>
          ))}
        </ol>
        <div
          aria-hidden="true"
          className="absolute right-7 top-1/2 z-10 hidden -translate-y-1/2 flex-col gap-2.5 min-[900px]:flex"
        >
          {SEQUENCE_STEPS.map((step, index) => (
            <i
              key={step.lead}
              data-part="rail-mark"
              data-active={index === 0}
              className="block h-[26px] w-0.5 rounded-sm bg-ink/15 transition-all duration-300 data-[active=true]:h-[42px] data-[active=true]:bg-ink"
            />
          ))}
        </div>
        <div
          data-part="document"
          className="absolute left-1/2 top-[52%] z-[2] w-[480px] -translate-x-1/2 -translate-y-1/2 opacity-0 transition-opacity duration-300 [transform-style:preserve-3d] will-change-transform"
        >
          <ContractSheet settled={false} />
        </div>
        <div className="absolute inset-x-5 top-1/2 z-[3] pl-6 min-[900px]:inset-x-auto min-[900px]:left-[53%] min-[900px]:top-[28%] min-[900px]:w-[min(36vw,470px)] min-[900px]:pl-0">
          <DeadlineResult settled={false} />
        </div>
        <WireOverlay />
        {keyPhrasesOf(DEADLINE_EXAMPLE.clauses).map((phrase) => (
          <span
            key={phrase}
            data-part="carrier"
            aria-hidden="true"
            className="pointer-events-none absolute left-0 top-0 z-[6] overflow-hidden whitespace-nowrap rounded-[2px] bg-highlight/90 font-serif text-[15px] leading-[1.3] text-[#2b2e33] opacity-0 shadow-[0_10px_24px_-12px_rgba(0,0,0,0.35)]"
          >
            <span className="inline-block origin-top-left scale-[var(--carrier-text-scale,1)]">{phrase}</span>
          </span>
        ))}
      </div>
    </section>
  );
}

function SequenceCaptions() {
  return (
    <div className="pointer-events-none absolute inset-x-0 top-[3vh] z-10 min-[900px]:top-[5vh]">
      {SEQUENCE_STEPS.map((step, index) => (
        <div key={step.lead} data-part="caption" className="invisible absolute inset-x-0 px-5 text-center opacity-0">
          <p aria-hidden="true" className="font-mono text-xs tracking-[0.12em] text-ink-soft">
            0{index + 1} / 0{SEQUENCE_STEPS.length}
          </p>
          <p aria-hidden="true" className="mt-2 font-serif text-2xl font-light leading-[1.1] tracking-[-0.02em] min-[900px]:text-[clamp(26px,2.8vw,38px)]">
            {step.lead}
            {step.emphasis && <em className="text-seal">{step.emphasis}</em>}
          </p>
          <p data-part="caption-text" aria-hidden="true" className="mt-1.5 text-[15.5px] text-ink-soft">
            {step.text}
          </p>
          {index === SEQUENCE_STEPS.length - 1 && (
            // On shorter stages the button would cover the contract or the timeline; the header still links to the free check.
            <Link
              data-part="caption-action"
              href="/free-check"
              className="pointer-events-auto mt-[18px] hidden rounded-lg bg-ink px-5 py-3 text-[15px] font-medium text-paper hover:bg-ink/85 min-[900px]:inline-block [@media(height<800px),(width<1300px)_and_(height<960px)]:hidden"
            >
              Request a free check
            </Link>
          )}
        </div>
      ))}
    </div>
  );
}
