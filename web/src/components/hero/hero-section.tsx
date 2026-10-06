"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import {
  getHeroMode,
  getServerHeroMode,
  isPortraitViewport,
  loadSceneFonts,
  subscribeToHeroMode,
  subscribeToViewport,
  type SceneFonts,
} from "./hero-environment";
import { SHEETS } from "./sheets";
import { HERO_STEPS } from "./steps";
import { useScrollProgress } from "./use-scroll-progress";

const PaperScene = dynamic(() => import("./paper-scene"), { ssr: false });

export function HeroSection() {
  const mode = useSyncExternalStore(subscribeToHeroMode, getHeroMode, getServerHeroMode);
  const portrait = useSyncExternalStore(subscribeToViewport, isPortraitViewport, () => false);
  const [fonts, setFonts] = useState<SceneFonts | null>(null);
  const [onScreen, setOnScreen] = useState(true);
  const trackRef = useRef<HTMLElement>(null);
  const stageRef = useRef<HTMLDivElement>(null);
  const animated = mode === "animated";
  const progressRef = useScrollProgress(trackRef, animated);

  useEffect(() => {
    let cancelled = false;
    loadSceneFonts().then((loaded) => {
      if (!cancelled) {
        setFonts(loaded);
      }
    });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    const stage = stageRef.current;
    if (!stage) {
      return;
    }
    const observer = new IntersectionObserver(([entry]) => setOnScreen(entry.isIntersecting));
    observer.observe(stage);
    return () => observer.disconnect();
  }, []);

  return (
    <section ref={trackRef} aria-labelledby="hero-title" className={animated ? "relative h-[520vh]" : "relative"}>
      <div
        ref={stageRef}
        className={
          animated
            ? "sticky top-[72px] h-[calc(100svh-72px)] overflow-hidden"
            : mode === "text"
              ? "relative overflow-hidden py-24"
              : "relative h-[78svh] overflow-hidden"
        }
      >
        {mode !== "text" && fonts && (
          <div aria-hidden="true" className={animated ? "absolute inset-0" : "absolute inset-x-0 top-0 bottom-[42%]"}>
            <PaperScene
              progressRef={progressRef}
              overlayRef={stageRef}
              fonts={fonts}
              animated={animated}
              portrait={portrait}
              active={onScreen}
            />
          </div>
        )}
        <div
          data-hero-copy
          className={
            mode === "text"
              ? "relative z-10 px-6 text-center"
              : "pointer-events-none absolute inset-x-0 bottom-[8vh] z-10 px-6 text-center"
          }
        >
          <h1 id="hero-title" className="text-[clamp(44px,6.4vw,88px)] leading-[0.98]">
            Your contracts, <em className="text-seal">checked.</em>
          </h1>
          <p className="mt-4 text-[17px] text-ink-soft">Forward the paperwork. We tell you what it means for your money.</p>
          <Link
            href="/free-check"
            className="pointer-events-auto mt-6 inline-block rounded-lg bg-ink px-5 py-3 text-[14.5px] font-medium text-paper hover:bg-ink/85"
          >
            Request a free check
          </Link>
        </div>
        {animated && <SceneOverlay portrait={portrait} />}
      </div>
      <ol className={animated ? "sr-only" : "page-container grid gap-6 py-16 md:grid-cols-4"}>
        {HERO_STEPS.map((step, index) => (
          <li key={step.title}>
            <p className="font-mono text-[12px] tracking-[0.12em] text-ink-soft">
              0{index + 1} / 0{HERO_STEPS.length}
            </p>
            <p className="mt-2 font-serif text-2xl font-light">{step.title}</p>
            <p className="mt-1 text-[15px] text-ink-soft">{step.text}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

function SceneOverlay({ portrait }: { portrait: boolean }) {
  return (
    <>
      <div data-caption aria-hidden="true" className="pointer-events-none absolute inset-x-0 bottom-[6vh] z-10 px-6 text-center opacity-0">
        <p data-example-label className="mb-3 font-mono text-[11px] tracking-[0.12em] text-ink-soft opacity-0">
          EXAMPLE DOCUMENTS
        </p>
        <p data-caption-count className="font-mono text-[12px] tracking-[0.12em] text-ink-soft">
          01 / 0{HERO_STEPS.length}
        </p>
        <p data-caption-title className="mt-2 font-serif text-[clamp(26px,3vw,40px)] font-light tracking-[-0.02em]">
          {HERO_STEPS[0].title}
        </p>
        <p data-caption-text className="mt-1.5 text-[15px] text-ink-soft">
          {HERO_STEPS[0].text}
        </p>
      </div>
      <div aria-hidden="true" className="absolute right-8 top-1/2 z-10 hidden -translate-y-1/2 flex-col gap-2.5 md:flex">
        {HERO_STEPS.map((step, index) => (
          <i
            key={step.title}
            data-rail-mark
            data-active={index === 0}
            className="block h-[26px] w-0.5 rounded-sm bg-ink/15 transition-all duration-300 data-[active=true]:h-[42px] data-[active=true]:bg-ink"
          />
        ))}
      </div>
      <div
        className={
          portrait
            ? "pointer-events-none absolute inset-x-6 top-6 z-10 flex flex-col items-start gap-1.5"
            : "pointer-events-none absolute inset-0 z-10"
        }
      >
        {SHEETS.map((sheet) => (
          <div
            key={sheet.title}
            data-tag
            data-side={portrait ? "right" : sheet.tag.side}
            className={`${portrait ? "" : "absolute left-0 top-0 whitespace-nowrap"} rounded border border-ink/10 bg-card px-2.5 py-1.5 text-[12.5px] opacity-0 shadow-[0_10px_24px_-14px_rgba(0,0,0,0.35)] data-[side=left]:border-r-[3px] data-[side=left]:border-r-seal data-[side=right]:border-l-[3px] data-[side=right]:border-l-seal`}
          >
            <b className="mr-1.5 font-mono text-[11.5px] font-medium text-seal">{sheet.tag.reference}</b>
            {sheet.tag.text}
          </div>
        ))}
      </div>
    </>
  );
}
