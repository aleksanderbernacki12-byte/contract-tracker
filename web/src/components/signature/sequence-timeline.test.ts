import { readFileSync } from "node:fs";
import { describe, expect, it } from "vitest";
import {
  CAPTION_WINDOWS,
  STATIC_SEQUENCE_QUERY,
  TIMELINE_RANGE,
  easeInOutCubic,
  layoutFor,
  sequenceFrame,
  timelineOffset,
  wideDocumentFit,
} from "./sequence-timeline";

const samples = Array.from({ length: 1001 }, (_, index) => index / 1000);

describe("layout and easing", () => {
  it("switches to the wide layout at 900px", () => {
    expect(layoutFor(899)).toBe("narrow");
    expect(layoutFor(900)).toBe("wide");
  });

  it("eases in and out symmetrically", () => {
    expect(easeInOutCubic(0)).toBe(0);
    expect(easeInOutCubic(0.5)).toBeCloseTo(0.5);
    expect(easeInOutCubic(1)).toBe(1);
    expect(easeInOutCubic(0.25)).toBeLessThan(0.25);
  });
});

describe("sequenceFrame at the ends", () => {
  it("starts with the hero shown and the contract tilted to the right", () => {
    const frame = sequenceFrame(0, "wide");
    expect(frame.heroOpacity).toBe(1);
    expect(frame.documentPose).toEqual({ x: 0.2, y: 0.03, z: -70, rotateX: 24, rotateZ: -5, scale: 0.8 });
    expect(frame.captionOpacities).toEqual([0, 0, 0, 0]);
    expect(frame.highlights).toEqual([0, 0]);
    expect(frame.termFlight).toBe(0);
    expect(frame.card).toBe(0);
    expect(frame.wire).toBe(0);
  });

  it("ends with the contract on the left and the dated answer tied to its source", () => {
    const frame = sequenceFrame(1, "wide");
    expect(frame.heroOpacity).toBe(0);
    expect(frame.documentPose.x).toBeCloseTo(-0.23);
    expect(frame.documentPose.scale).toBeCloseTo(0.84);
    expect(frame.documentPose.rotateX).toBeCloseTo(0);
    expect(frame.highlights).toEqual([1, 1]);
    expect(frame.dim).toBe(1);
    expect(frame.captionOpacities).toEqual([0, 0, 0, 1]);
    expect(frame.card).toBe(1);
    expect(frame.wire).toBe(1);
  });

  it("stacks the narrow layout: centred, then moved up and shrunk", () => {
    const start = sequenceFrame(0, "narrow").documentPose;
    const end = sequenceFrame(1, "narrow").documentPose;
    expect(start.x).toBe(0);
    expect(start.y).toBeCloseTo(0.2);
    expect(start.scale).toBeCloseTo(0.66);
    expect(end.x).toBe(0);
    expect(end.y).toBeCloseTo(-0.17);
    expect(end.scale).toBeCloseTo(0.62);
  });
});

describe("captions", () => {
  it("has one window per step, back to back", () => {
    expect(CAPTION_WINDOWS).toHaveLength(4);
    CAPTION_WINDOWS.slice(1).forEach(([start], index) => expect(start).toBe(CAPTION_WINDOWS[index][1]));
  });

  it("never shows more than one caption in total", () => {
    for (const progress of samples) {
      const total = sequenceFrame(progress, "wide").captionOpacities.reduce((sum, value) => sum + value, 0);
      expect(total).toBeLessThanOrEqual(1 + 1e-9);
    }
  });

  it("marks the step whose caption is showing", () => {
    expect(sequenceFrame(0, "wide").activeStep).toBe(0);
    expect(sequenceFrame(0.2, "wide").activeStep).toBe(0);
    expect(sequenceFrame(0.4, "wide").activeStep).toBe(1);
    expect(sequenceFrame(0.6, "wide").activeStep).toBe(2);
    expect(sequenceFrame(0.9, "wide").activeStep).toBe(3);
    expect(sequenceFrame(1, "wide").activeStep).toBe(3);
  });
});

describe("choreography order", () => {
  it("highlights the term sentence before the notice sentence", () => {
    const frame = sequenceFrame(0.355, "wide");
    expect(frame.highlights[0]).toBeGreaterThan(frame.highlights[1]);
    expect(sequenceFrame(0.36, "wide").highlights[0]).toBeCloseTo(1);
  });

  it("lands the term phrase before the axis finishes and the notice phrase as the bar appears", () => {
    expect(sequenceFrame(0.61, "wide").termFlight).toBeCloseTo(1);
    expect(sequenceFrame(0.61, "wide").axis).toBeLessThan(1);
    expect(sequenceFrame(0.735, "wide").noticeFlight).toBeCloseTo(1);
    expect(sequenceFrame(0.74, "wide").noticeBar).toBeGreaterThan(0);
  });

  it("draws the wire only once the calendar card is nearly in place", () => {
    for (const progress of samples) {
      const frame = sequenceFrame(progress, "wide");
      if (frame.wire > 0) {
        expect(frame.card).toBeGreaterThan(0.9);
      }
    }
  });
});

describe("wideDocumentFit", () => {
  it("leaves the contract alone when it already sits below the captions", () => {
    expect(wideDocumentFit(928, 147, 483, 574)).toEqual({ scale: 1, offsetY: 0 });
  });

  it("only moves the contract down when it fits but would touch the captions", () => {
    const fit = wideDocumentFit(828, 142, 431, 574);
    expect(fit.scale).toBe(1);
    expect(fit.offsetY).toBeCloseTo(142 + 16 + 287 - 431);
  });

  it("shrinks the contract into the band below the captions on a short stage", () => {
    const fit = wideDocumentFit(578, 127, 301, 574);
    const height = 574 * fit.scale;
    const top = 301 + fit.offsetY - height / 2;
    expect(fit.scale).toBeLessThan(1);
    expect(top).toBeCloseTo(127 + 16);
    expect(top + height).toBeCloseTo(578 - 24);
  });

  it("keeps a usable scale when the band below the captions is empty or the contract has no height", () => {
    expect(wideDocumentFit(300, 400, 150, 574).scale).toBe(0.5);
    expect(wideDocumentFit(300, 400, 150, 0)).toEqual({ scale: 1, offsetY: 0 });
  });
});

describe("timelineOffset", () => {
  it("maps the ends of the range to 0 and 1", () => {
    expect(timelineOffset(TIMELINE_RANGE.start)).toBe(0);
    expect(timelineOffset(TIMELINE_RANGE.end)).toBe(1);
  });

  it("puts the last day to give notice just before the end of the term", () => {
    const lastDay = timelineOffset("2028-09-29");
    const termEnd = timelineOffset("2028-12-31");
    expect(lastDay).toBeGreaterThan(0.8);
    expect(termEnd).toBeGreaterThan(lastDay);
    expect(termEnd).toBeLessThan(1);
  });
});

describe("STATIC_SEQUENCE_QUERY", () => {
  it("matches the media query globals.css uses to pick the variant before hydration", () => {
    const css = readFileSync(new URL("../../app/globals.css", import.meta.url), "utf8");
    expect(css.split(`@media ${STATIC_SEQUENCE_QUERY} {`)).toHaveLength(3);
  });
});
