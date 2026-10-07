import { DEADLINE_EXAMPLE } from "@/content/examples";
import { requirePart, requireParts } from "./dom-parts";
import {
  BACK_SHEETS,
  DIMMED_OPACITY,
  TIMELINE_GEOMETRY,
  backSheetTransform,
  clamp01,
  layoutFor,
  lerp,
  sequenceFrame,
  timelineOffset,
  wideDocumentFit,
  type DocumentFit,
  type SequenceLayout,
} from "./sequence-timeline";
import { collectWireParts, drawWire, firstLineBox, relativeBox, type Box, type WireParts } from "./sequence-wire";

const DOCUMENT_WIDTH = 480;
const NARROW_GUTTER = 40;
const HERO_LIFT = { wide: 40, narrow: 30 } as const;
const CAPTION_RISE = 10;
const CARD_RISE = 26;
const AXIS_CARRIER_HEIGHT = 8;
const CARRIER_TEXT_FADE = { start: 0.35, end: 0.8 } as const;

export type SequenceParts = {
  hero: HTMLElement;
  heroActions: HTMLElement;
  document: HTMLElement;
  sheet: HTMLElement;
  backSheets: HTMLElement[];
  captions: HTMLElement[];
  captionTexts: HTMLElement[];
  captionAction: HTMLElement;
  railMarks: HTMLElement[];
  highlights: HTMLElement[];
  keyPhrases: HTMLElement[];
  dimmed: HTMLElement[];
  sourceNumber: HTMLElement;
  sourceBadge: HTMLElement;
  timeline: HTMLElement;
  axis: HTMLElement;
  ticks: HTMLElement[];
  startMarks: HTMLElement[];
  endMarks: HTMLElement[];
  noticeBar: HTMLElement;
  pin: HTMLElement;
  pinLabel: HTMLElement;
  weekendNote: HTMLElement;
  card: HTMLElement;
  carriers: HTMLElement[];
  wire: WireParts;
};

export function collectSequenceParts(stage: HTMLElement): SequenceParts {
  return {
    hero: requirePart(stage, "hero"),
    heroActions: requirePart(stage, "hero-actions"),
    document: requirePart(stage, "document"),
    sheet: requirePart(stage, "sheet"),
    backSheets: requireParts(stage, "back-sheet"),
    captions: requireParts(stage, "caption"),
    captionTexts: requireParts(stage, "caption-text"),
    captionAction: requirePart(stage, "caption-action"),
    railMarks: requireParts(stage, "rail-mark"),
    highlights: requireParts(stage, "highlight"),
    keyPhrases: requireParts(stage, "key-phrase"),
    dimmed: requireParts(stage, "dimmed"),
    sourceNumber: requirePart(stage, "source-number"),
    sourceBadge: requirePart(stage, "source-badge"),
    timeline: requirePart(stage, "timeline"),
    axis: requirePart(stage, "axis"),
    ticks: requireParts(stage, "tick"),
    startMarks: requireParts(stage, "start-mark"),
    endMarks: requireParts(stage, "end-mark"),
    noticeBar: requirePart(stage, "notice-bar"),
    pin: requirePart(stage, "pin"),
    pinLabel: requirePart(stage, "pin-label"),
    weekendNote: requirePart(stage, "weekend-note"),
    card: requirePart(stage, "card"),
    carriers: requireParts(stage, "carrier"),
    wire: collectWireParts(stage),
  };
}

function setOpacity(elements: HTMLElement | HTMLElement[], opacity: number): void {
  for (const element of Array.isArray(elements) ? elements : [elements]) {
    element.style.opacity = String(opacity);
  }
}

function placeCarrier(
  carrier: HTMLElement,
  from: Box,
  to: Box,
  flight: number,
  landedOpacity: number,
  sourceTextScale: number,
): void {
  const opacity = flight >= 1 ? landedOpacity : 1;
  if (flight <= 0 || opacity <= 0) {
    carrier.style.opacity = "0";
    return;
  }
  const textFade = clamp01((flight - CARRIER_TEXT_FADE.start) / (CARRIER_TEXT_FADE.end - CARRIER_TEXT_FADE.start));
  carrier.style.opacity = String(opacity);
  carrier.style.width = `${lerp(from.width, to.width, flight)}px`;
  carrier.style.height = `${lerp(from.height, to.height, flight)}px`;
  carrier.style.transform = `translate(${lerp(from.left, to.left, flight)}px, ${lerp(from.top, to.top, flight)}px)`;
  carrier.style.color = `rgba(43, 46, 51, ${1 - textFade})`;
  carrier.style.setProperty("--carrier-text-scale", String(lerp(sourceTextScale, 1, flight)));
}

function bottomWithin(element: HTMLElement, ancestor: HTMLElement): number {
  let bottom = element.offsetHeight;
  for (let node: Element | null = element; node instanceof HTMLElement && node !== ancestor; node = node.offsetParent) {
    bottom += node.offsetTop;
  }
  return bottom;
}

function documentFit(stage: HTMLElement, parts: SequenceParts, layout: SequenceLayout): DocumentFit {
  if (layout === "narrow") {
    return { scale: Math.min(1, (stage.clientWidth - NARROW_GUTTER) / DOCUMENT_WIDTH), offsetY: 0 };
  }
  const captionBottom = Math.max(
    ...[...parts.captionTexts, parts.captionAction].map((element) => bottomWithin(element, stage)),
  );
  return wideDocumentFit(stage.clientHeight, captionBottom, parts.document.offsetTop, parts.document.offsetHeight);
}

export function applyFrame(stage: HTMLElement, parts: SequenceParts, progress: number): void {
  const width = stage.clientWidth;
  const height = stage.clientHeight;
  const layout = layoutFor(window.innerWidth);
  const frame = sequenceFrame(progress, layout);
  const fit = documentFit(stage, parts, layout);
  const pose = frame.documentPose;
  const textScale = pose.scale * fit.scale;

  setOpacity(parts.hero, frame.heroOpacity);
  parts.hero.style.transform = `translateY(${-HERO_LIFT[layout] * frame.heroLift}px)`;
  parts.heroActions.style.visibility = frame.heroOpacity === 0 ? "hidden" : "";
  parts.hero.style.pointerEvents = frame.heroOpacity < 0.5 ? "none" : "";

  parts.document.style.opacity = "1";
  parts.document.style.transform =
    `translate3d(${pose.x * width}px, ${pose.y * height + fit.offsetY}px, ${pose.z}px) ` +
    `rotateX(${pose.rotateX}deg) rotateZ(${pose.rotateZ}deg) scale(${textScale})`;
  const lift = frame.documentLift;
  parts.sheet.style.boxShadow =
    `0 ${lerp(24, 70, lift)}px ${lerp(40, 100, lift)}px -36px rgba(23, 25, 30, ${lerp(0.3, 0.42, lift)}), ` +
    "0 0 0 1px rgba(23, 25, 30, 0.05)";
  parts.backSheets.forEach((sheet, index) => {
    sheet.style.transform = backSheetTransform(BACK_SHEETS[index], frame.backSheetsSpread);
    sheet.style.opacity = String(frame.backSheetsOpacity);
  });

  parts.captions.forEach((caption, index) => {
    const opacity = frame.captionOpacities[index];
    caption.style.opacity = String(opacity);
    caption.style.transform = `translateY(${(1 - opacity) * CAPTION_RISE}px)`;
    caption.style.visibility = opacity === 0 ? "hidden" : "visible";
  });
  parts.railMarks.forEach((mark, index) => {
    mark.dataset.active = String(index === frame.activeStep);
  });

  parts.highlights.forEach((highlight, index) => {
    highlight.style.backgroundSize = `${frame.highlights[index] * 100}% 100%`;
  });
  setOpacity(parts.dimmed, lerp(1, DIMMED_OPACITY, frame.dim));
  setOpacity(parts.sourceBadge, frame.sourceBadge);
  setOpacity(parts.sourceNumber, 1 - frame.sourceBadge);

  parts.axis.style.transform = `scaleX(${frame.axis})`;
  setOpacity(parts.ticks, frame.axis);
  setOpacity(parts.startMarks, frame.startMark);
  setOpacity(parts.endMarks, frame.endMark);
  parts.noticeBar.style.opacity = frame.noticeBar > 0 ? "1" : "0";
  setOpacity(parts.pin, frame.pin);
  parts.pin.style.transform = `scaleY(${frame.pin})`;
  setOpacity(parts.pinLabel, frame.pinLabel);
  setOpacity(parts.weekendNote, frame.weekendNote);
  setOpacity(parts.card, frame.card);
  parts.card.style.transform = `translateY(${(1 - frame.card) * CARD_RISE}px) scale(${lerp(0.94, 1, frame.card)})`;

  const origin = stage.getBoundingClientRect();
  const timeline = relativeBox(parts.timeline, origin);
  const barStart = timelineOffset(DEADLINE_EXAMPLE.noticeDayBeforeAdjustment);
  const barEnd = timelineOffset(DEADLINE_EXAMPLE.termEnd);
  const [termPhrase, noticePhrase] = parts.keyPhrases;
  const [termCarrier, noticeCarrier] = parts.carriers;
  placeCarrier(
    termCarrier,
    firstLineBox(termPhrase, origin),
    {
      left: timeline.left,
      top: timeline.top + TIMELINE_GEOMETRY.axisTop - AXIS_CARRIER_HEIGHT / 2,
      width: timeline.width,
      height: AXIS_CARRIER_HEIGHT,
    },
    frame.termFlight,
    1 - frame.axis,
    textScale,
  );
  placeCarrier(
    noticeCarrier,
    firstLineBox(noticePhrase, origin),
    {
      left: timeline.left + barStart * timeline.width,
      top: timeline.top + TIMELINE_GEOMETRY.barTop,
      width: (barEnd - barStart) * timeline.width,
      height: TIMELINE_GEOMETRY.barHeight,
    },
    frame.noticeFlight,
    1 - frame.noticeBar,
    textScale,
  );

  drawWire(stage, parts.wire, layout, frame.wire);
}
