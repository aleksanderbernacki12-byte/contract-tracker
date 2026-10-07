import { requirePart, requireParts } from "./dom-parts";
import type { SequenceLayout } from "./sequence-timeline";

export type Box = { left: number; top: number; width: number; height: number };
export type Point = { x: number; y: number };
export type WireGeometry = { start: Point; end: Point; path: string };
export type WireParts = {
  path: SVGPathElement;
  start: SVGCircleElement;
  end: SVGCircleElement;
  phrase: HTMLElement;
  quote: HTMLElement;
};

const WIDE_CURVE = 90;
const NARROW_RAIL = 10;
const NARROW_DROP = 47;
const QUOTE_GAP = 6;
const QUOTE_FIRST_LINE = 12;
const PHRASE_BASELINE_INSET = 4;

export function wireGeometry(phrase: Box, quote: Box, layout: SequenceLayout): WireGeometry {
  const end = { x: quote.left - QUOTE_GAP, y: quote.top + QUOTE_FIRST_LINE };
  if (layout === "wide") {
    const start = { x: phrase.left + phrase.width, y: phrase.top + phrase.height / 2 };
    const curveStart = Math.max(start.x, end.x - 2 * WIDE_CURVE);
    const controlX = Math.max(curveStart, end.x - WIDE_CURVE);
    return {
      start,
      end,
      path:
        `M${start.x},${start.y} L${curveStart},${start.y} ` +
        `C${controlX},${start.y} ${controlX},${end.y} ${end.x},${end.y}`,
    };
  }
  const start = { x: phrase.left, y: phrase.top + phrase.height - PHRASE_BASELINE_INSET };
  return {
    start,
    end,
    path:
      `M${start.x},${start.y} C${start.x},${start.y + NARROW_DROP} ` +
      `${NARROW_RAIL},${start.y + NARROW_DROP} ${NARROW_RAIL},${start.y + 2 * NARROW_DROP} ` +
      `L${NARROW_RAIL},${end.y - NARROW_DROP} C${NARROW_RAIL},${end.y} ${NARROW_RAIL},${end.y} ${end.x},${end.y}`,
  };
}

function boxRelativeTo(rect: DOMRect, origin: DOMRect): Box {
  return { left: rect.left - origin.left, top: rect.top - origin.top, width: rect.width, height: rect.height };
}

export function relativeBox(element: Element, origin: DOMRect): Box {
  return boxRelativeTo(element.getBoundingClientRect(), origin);
}

export function firstLineBox(element: Element, origin: DOMRect): Box {
  const lines = element.getClientRects();
  return boxRelativeTo(lines.length > 0 ? lines[0] : element.getBoundingClientRect(), origin);
}

function lastLineBox(element: Element, origin: DOMRect): Box {
  const lines = element.getClientRects();
  return boxRelativeTo(lines.length > 0 ? lines[lines.length - 1] : element.getBoundingClientRect(), origin);
}

export function collectWireParts(root: HTMLElement): WireParts {
  const [, noticePhrase] = requireParts<HTMLElement>(root, "key-phrase");
  return {
    path: requirePart<SVGPathElement>(root, "wire-path"),
    start: requirePart<SVGCircleElement>(root, "wire-start"),
    end: requirePart<SVGCircleElement>(root, "wire-end"),
    phrase: noticePhrase,
    quote: requirePart<HTMLElement>(root, "source-quote"),
  };
}

export function drawWire(root: HTMLElement, parts: WireParts, layout: SequenceLayout, drawn: number): void {
  const origin = root.getBoundingClientRect();
  const geometry = wireGeometry(lastLineBox(parts.phrase, origin), relativeBox(parts.quote, origin), layout);
  parts.path.setAttribute("d", geometry.path);
  parts.path.style.strokeDashoffset = String(1 - drawn);
  parts.start.setAttribute("cx", String(geometry.start.x));
  parts.start.setAttribute("cy", String(geometry.start.y));
  parts.end.setAttribute("cx", String(geometry.end.x));
  parts.end.setAttribute("cy", String(geometry.end.y));
  parts.start.style.opacity = drawn > 0 ? "1" : "0";
  parts.end.style.opacity = drawn >= 1 ? "1" : "0";
}
