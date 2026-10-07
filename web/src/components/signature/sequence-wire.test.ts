import { describe, expect, it } from "vitest";
import { wireGeometry } from "./sequence-wire";

const phrase = { left: 200, top: 300, width: 150, height: 20 };
const quote = { left: 700, top: 500, width: 300, height: 40 };

describe("wireGeometry", () => {
  it("runs level from the end of the phrase, then curves down to the quote on wide screens", () => {
    expect(wireGeometry(phrase, quote, "wide")).toEqual({
      start: { x: 350, y: 310 },
      end: { x: 694, y: 512 },
      path: "M350,310 L514,310 C604,310 604,512 694,512",
    });
  });

  it("skips the level run on wide screens when the phrase ends close to the quote", () => {
    expect(wireGeometry({ ...phrase, left: 400 }, quote, "wide").path).toBe(
      "M550,310 L550,310 C604,310 604,512 694,512",
    );
  });

  it("never curls back past the phrase on wide screens when the phrase ends right next to the quote", () => {
    expect(wireGeometry({ ...phrase, left: 500 }, quote, "wide").path).toBe(
      "M650,310 L650,310 C650,310 650,512 694,512",
    );
  });

  it("drops from the phrase onto a rail in the left margin and runs straight down it to the quote on narrow screens", () => {
    expect(wireGeometry(phrase, quote, "narrow")).toEqual({
      start: { x: 200, y: 316 },
      end: { x: 694, y: 512 },
      path: "M200,316 C200,363 10,363 10,410 L10,465 C10,512 10,512 694,512",
    });
  });
});
