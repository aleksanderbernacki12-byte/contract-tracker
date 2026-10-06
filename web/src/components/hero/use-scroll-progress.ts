import { useEffect, useRef, type RefObject } from "react";
import { HEADER_HEIGHT } from "./hero-environment";
import { clamp01 } from "./scene-timeline";

export type ScrollProgress = { target: number; current: number };

export function useScrollProgress(trackRef: RefObject<HTMLElement | null>, enabled: boolean): RefObject<ScrollProgress> {
  const progressRef = useRef<ScrollProgress>({ target: 0, current: 0 });

  useEffect(() => {
    const progress = progressRef.current;
    if (!enabled) {
      progress.target = 1;
      progress.current = 1;
      return;
    }

    function readScroll() {
      const track = trackRef.current;
      if (!track) {
        return;
      }
      const scrollable = track.offsetHeight - (window.innerHeight - HEADER_HEIGHT);
      progress.target = scrollable > 0 ? clamp01((HEADER_HEIGHT - track.getBoundingClientRect().top) / scrollable) : 0;
    }

    readScroll();
    window.addEventListener("scroll", readScroll, { passive: true });
    window.addEventListener("resize", readScroll);
    return () => {
      window.removeEventListener("scroll", readScroll);
      window.removeEventListener("resize", readScroll);
    };
  }, [trackRef, enabled]);

  return progressRef;
}
