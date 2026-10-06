import { describe, expect, it } from "vitest";
import {
  activeStep,
  cameraSettle,
  captionOpacity,
  clamp01,
  easeInOutCubic,
  heroOpacity,
  highlightProgress,
  sealOpacity,
  stackingProgress,
  stampState,
  tagOpacity,
} from "./scene-timeline";

describe("clamp01 and easing", () => {
  it("clamps to the unit interval", () => {
    expect(clamp01(-0.5)).toBe(0);
    expect(clamp01(0.4)).toBe(0.4);
    expect(clamp01(1.7)).toBe(1);
  });

  it("eases in and out symmetrically", () => {
    expect(easeInOutCubic(0)).toBe(0);
    expect(easeInOutCubic(0.5)).toBeCloseTo(0.5);
    expect(easeInOutCubic(1)).toBe(1);
    expect(easeInOutCubic(0.25)).toBeLessThan(0.25);
  });
});

describe("hero copy and caption", () => {
  it("fades the hero copy out in the first seventh of the scroll", () => {
    expect(heroOpacity(0)).toBe(1);
    expect(heroOpacity(0.1)).toBeCloseTo(0.3);
    expect(heroOpacity(0.2)).toBe(0);
  });

  it("fades the caption in between 0.1 and 0.16", () => {
    expect(captionOpacity(0.1)).toBe(0);
    expect(captionOpacity(0.13)).toBeCloseTo(0.5);
    expect(captionOpacity(0.16)).toBeCloseTo(1);
  });

  it("switches step at 0.3, 0.5 and 0.7", () => {
    expect(activeStep(0)).toBe(0);
    expect(activeStep(0.299)).toBe(0);
    expect(activeStep(0.3)).toBe(1);
    expect(activeStep(0.5)).toBe(2);
    expect(activeStep(0.7)).toBe(3);
    expect(activeStep(1)).toBe(3);
  });

  it("settles the camera over the first 0.3", () => {
    expect(cameraSettle(0)).toBe(0);
    expect(cameraSettle(0.3)).toBe(1);
  });
});

describe("highlights and tags", () => {
  it("sweeps each highlight over 0.12, staggered by 0.045 per sheet", () => {
    expect(highlightProgress(0.3, 0)).toBe(0);
    expect(highlightProgress(0.42, 0)).toBeCloseTo(1);
    expect(highlightProgress(0.42, 1)).toBeLessThan(1);
    expect(highlightProgress(0.465, 1)).toBeCloseTo(1);
  });

  it("shows tags from 0.5 (staggered) and hides them from 0.68", () => {
    expect(tagOpacity(0.5, 0)).toBe(0);
    expect(tagOpacity(0.6, 0)).toBeCloseTo(1);
    expect(tagOpacity(0.55, 2)).toBe(0);
    expect(tagOpacity(0.7, 0)).toBeCloseTo(0.5);
    expect(tagOpacity(0.72, 0)).toBeCloseTo(0);
  });
});

describe("stacking, stamp and seal", () => {
  it("stacks the sheets between 0.7 and 0.84", () => {
    expect(stackingProgress(0.7)).toBe(0);
    expect(stackingProgress(0.84)).toBeCloseTo(1);
  });

  it("shows, lowers and lifts the stamp", () => {
    expect(stampState(0.7).visible).toBe(false);
    expect(stampState(0.75)).toEqual({ visible: true, descend: 0, lift: 0 });
    expect(stampState(0.88).descend).toBeCloseTo(1);
    expect(stampState(0.925).lift).toBe(0);
    expect(stampState(1).lift).toBeCloseTo(1);
  });

  it("presses the seal between 0.885 and 0.905", () => {
    expect(sealOpacity(0.88)).toBe(0);
    expect(sealOpacity(0.905)).toBeCloseTo(1);
  });
});
