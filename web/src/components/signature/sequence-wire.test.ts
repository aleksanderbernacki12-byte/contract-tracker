import { describe, expect, it } from "vitest";
import { wireGeometry } from "./sequence-wire";

const phrase = { left: 200, top: 300, width: 150, height: 20 };
const quote = { left: 700, top: 500, width: 300, height: 40 };

describe("wireGeometry", () => {
  it("runs sideways from the end of the phrase to the quote on wide screens", () => {
    expect(wireGeometry(phrase, quote, "wide")).toEqual({
      start: { x: 350, y: 310 },
      end: { x: 694, y: 512 },
      path: "M350,310 C440,310 604,512 694,512",
    });
  });

  it("runs down the left margin on narrow screens so it never crosses the timeline labels", () => {
    expect(wireGeometry(phrase, quote, "narrow")).toEqual({
      start: { x: 200, y: 316 },
      end: { x: 694, y: 512 },
      path: "M200,316 C6,356 6,472 694,512",
    });
  });
});
