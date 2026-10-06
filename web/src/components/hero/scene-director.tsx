import { useFrame } from "@react-three/fiber";
import { useMemo, useRef, type RefObject } from "react";
import * as THREE from "three";
import {
  SMOOTHING,
  activeStep,
  cameraSettle,
  captionOpacity,
  heroOpacity,
  stackingProgress,
  tagOpacity,
} from "./scene-timeline";
import { HERO_STEPS } from "./steps";
import type { ScrollProgress } from "./use-scroll-progress";

type OverlayElements = {
  hero: HTMLElement;
  caption: HTMLElement;
  count: HTMLElement;
  title: HTMLElement;
  text: HTMLElement;
  example: HTMLElement;
  railMarks: HTMLElement[];
  tags: HTMLElement[];
};

function collectOverlayElements(root: HTMLElement): OverlayElements | null {
  const find = (selector: string) => root.querySelector<HTMLElement>(selector);
  const hero = find("[data-hero-copy]");
  const caption = find("[data-caption]");
  const count = find("[data-caption-count]");
  const title = find("[data-caption-title]");
  const text = find("[data-caption-text]");
  const example = find("[data-example-label]");
  if (!hero || !caption || !count || !title || !text || !example) {
    return null;
  }
  return {
    hero,
    caption,
    count,
    title,
    text,
    example,
    railMarks: [...root.querySelectorAll<HTMLElement>("[data-rail-mark]")],
    tags: [...root.querySelectorAll<HTMLElement>("[data-tag]")],
  };
}

type SceneDirectorProps = {
  progressRef: RefObject<ScrollProgress>;
  overlayRef: RefObject<HTMLElement | null>;
  anchorRefs: RefObject<THREE.Object3D | null>[];
  animated: boolean;
  portrait: boolean;
};

const lerp = THREE.MathUtils.lerp;

export function SceneDirector({ progressRef, overlayRef, anchorRefs, animated, portrait }: SceneDirectorProps) {
  const elementsRef = useRef<OverlayElements | null>(null);
  const shownStepRef = useRef(0);
  const projected = useMemo(() => new THREE.Vector3(), []);

  useFrame(({ camera, size }, delta) => {
    const progress = progressRef.current;
    progress.current += (progress.target - progress.current) * (1 - Math.pow(1 - SMOOTHING, delta * 60));
    const p = progress.current;
    const stacking = stackingProgress(p);

    if (camera instanceof THREE.PerspectiveCamera) {
      const fov = size.width < size.height ? 50 : 34;
      if (camera.fov !== fov) {
        camera.fov = fov;
        camera.updateProjectionMatrix();
      }
    }
    camera.position.set(0, lerp(8.6, 7.6, stacking), lerp(7.6, 6.2, stacking));
    camera.lookAt(0, lerp(portrait ? -2.3 : -1.2, -0.25, cameraSettle(p)), lerp(0.3, 0, stacking));
    camera.updateMatrixWorld();

    if (!animated) {
      if (elementsRef.current) {
        const staleHero = elementsRef.current.hero;
        staleHero.style.opacity = "";
        staleHero.style.transform = "";
        staleHero.style.visibility = "";
        elementsRef.current = null;
      }
      return;
    }
    if (!elementsRef.current && overlayRef.current) {
      elementsRef.current = collectOverlayElements(overlayRef.current);
    }
    const elements = elementsRef.current;
    if (!elements) {
      return;
    }

    const heroOpacityNow = heroOpacity(p);
    elements.hero.style.opacity = String(heroOpacityNow);
    elements.hero.style.visibility = heroOpacityNow > 0.01 ? "visible" : "hidden";
    elements.hero.style.transform = `translateY(${-p * 140}px)`;
    elements.caption.style.opacity = String(captionOpacity(p));

    const step = activeStep(p);
    if (step !== shownStepRef.current) {
      shownStepRef.current = step;
      elements.count.textContent = `0${step + 1} / 0${HERO_STEPS.length}`;
      elements.title.textContent = HERO_STEPS[step].title;
      elements.text.textContent = HERO_STEPS[step].text;
      elements.railMarks.forEach((mark, index) => {
        mark.dataset.active = String(index === step);
      });
    }

    let strongestTag = 0;
    elements.tags.forEach((tag, index) => {
      const opacity = tagOpacity(p, index);
      strongestTag = Math.max(strongestTag, opacity);
      tag.style.opacity = String(opacity);
      if (portrait) {
        tag.style.transform = "";
        return;
      }
      const anchor = anchorRefs[index]?.current;
      if (opacity === 0 || !anchor) {
        return;
      }
      anchor.getWorldPosition(projected).project(camera);
      const x = (projected.x * 0.5 + 0.5) * size.width;
      const y = (-projected.y * 0.5 + 0.5) * size.height;
      const shift = tag.dataset.side === "left" ? "calc(-100% - 10px)" : "10px";
      tag.style.transform = `translate(${x}px, ${y}px) translate(${shift}, -50%)`;
    });
    elements.example.style.opacity = String(strongestTag);
  });

  return null;
}
