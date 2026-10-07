import { describe, expect, it } from "vitest";
import { tabIndexAfterKey } from "./tab-navigation";

describe("tab keyboard navigation", () => {
  it("moves right and left, wrapping at the ends", () => {
    expect(tabIndexAfterKey(0, "ArrowRight", 3)).toBe(1);
    expect(tabIndexAfterKey(2, "ArrowRight", 3)).toBe(0);
    expect(tabIndexAfterKey(1, "ArrowLeft", 3)).toBe(0);
    expect(tabIndexAfterKey(0, "ArrowLeft", 3)).toBe(2);
  });

  it("jumps to the first and last tab", () => {
    expect(tabIndexAfterKey(1, "Home", 3)).toBe(0);
    expect(tabIndexAfterKey(1, "End", 3)).toBe(2);
  });

  it("ignores every other key", () => {
    expect(tabIndexAfterKey(1, "Enter", 3)).toBeNull();
    expect(tabIndexAfterKey(1, "ArrowDown", 3)).toBeNull();
  });
});
