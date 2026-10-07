export type SequenceLayout = "wide" | "narrow";

type TimeWindow = readonly [start: number, end: number];

export type DocumentPose = { x: number; y: number; z: number; rotateX: number; rotateZ: number; scale: number };

export type SequenceFrame = {
  heroOpacity: number;
  heroLift: number;
  // x is a fraction of the stage width and y of the stage height, so the frame stays independent of screen size.
  documentPose: DocumentPose;
  documentLift: number;
  backSheetsSpread: number;
  backSheetsOpacity: number;
  captionOpacities: number[];
  activeStep: number;
  highlights: [number, number];
  dim: number;
  sourceBadge: number;
  termFlight: number;
  noticeFlight: number;
  axis: number;
  startMark: number;
  endMark: number;
  noticeBar: number;
  pin: number;
  pinLabel: number;
  weekendNote: number;
  card: number;
  wire: number;
};

export const SMOOTHING = 0.12;
export const SETTLE_THRESHOLD = 0.0004;
export const WIDE_BREAKPOINT = 900;
export const DIMMED_OPACITY = 0.68;

// Below these sizes the animated final frame cuts off the calendar card or lets the caption, labels and contract collide.
// globals.css repeats this list so the server-rendered page shows the right variant before hydration.
export const STATIC_SEQUENCE_QUERY = [
  "(prefers-reduced-motion: reduce)",
  "(width < 900px) and (height < 1300px)",
  "(width < 1000px) and (height < 660px)",
  "(height < 640px)",
].join(", ");

const CAPTION_FADE = 0.025;
export const CAPTION_WINDOWS: readonly TimeWindow[] = [
  [0.1, 0.27],
  [0.27, 0.47],
  [0.47, 0.78],
  [0.78, 1.2],
];

export const TIMELINE_RANGE = { start: "2025-12-01", end: "2029-03-31" } as const;
export const TIMELINE_YEARS = [2026, 2027, 2028, 2029] as const;
export const TIMELINE_GEOMETRY = { height: 120, axisTop: 56, barTop: 50, barHeight: 14 } as const;

export const BACK_SHEETS = [
  { title: "Invoice 4471", depth: -30, rotate: -7, x: -40, y: 18, spreadRotate: -5, spreadX: -70, spreadY: 30 },
  { title: "Customer Agreement", depth: -15, rotate: 5, x: 36, y: -10, spreadRotate: 5, spreadX: 70, spreadY: 20 },
] as const;

export function layoutFor(viewportWidth: number): SequenceLayout {
  return viewportWidth >= WIDE_BREAKPOINT ? "wide" : "narrow";
}

export function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value));
}

export function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

export function lerp(from: number, to: number, t: number): number {
  return from + (to - from) * t;
}

function progressIn(progress: number, [start, end]: TimeWindow): number {
  return clamp01((progress - start) / (end - start));
}

function eased(progress: number, window: TimeWindow): number {
  return easeInOutCubic(progressIn(progress, window));
}

export function timelineOffset(isoDay: string): number {
  const start = Date.parse(TIMELINE_RANGE.start);
  return (Date.parse(isoDay) - start) / (Date.parse(TIMELINE_RANGE.end) - start);
}

export function backSheetTransform(sheet: (typeof BACK_SHEETS)[number], spread: number): string {
  return (
    `translateZ(${sheet.depth}px) rotate(${sheet.rotate + sheet.spreadRotate * spread}deg) ` +
    `translate(${sheet.x + sheet.spreadX * spread}px, ${sheet.y + sheet.spreadY * spread}px)`
  );
}

function documentPose(focus: number, slide: number, layout: SequenceLayout): DocumentPose {
  const tilt = { z: lerp(-70, 0, focus), rotateX: lerp(24, 0, focus), rotateZ: lerp(-5, 0, focus) };
  if (layout === "wide") {
    return {
      x: lerp(lerp(0.2, 0, focus), -0.23, slide),
      y: lerp(0.03, 0, focus),
      ...tilt,
      scale: lerp(lerp(0.8, 1, focus), 0.84, slide),
    };
  }
  return {
    x: 0,
    y: lerp(lerp(0.2, 0.04, focus), -0.17, slide),
    ...tilt,
    scale: lerp(lerp(0.66, 0.86, focus), 0.62, slide),
  };
}

export type DocumentFit = { scale: number; offsetY: number };

const WIDE_CAPTION_GAP = 16;
const WIDE_BOTTOM_GAP = 24;
const MIN_WIDE_DOCUMENT_SCALE = 0.5;

// On short wide screens the contract at full size would run under the captions, so it shrinks into the band
// between the caption text and the bottom of the stage and moves down just enough to clear the captions.
export function wideDocumentFit(
  stageHeight: number,
  captionBottom: number,
  documentCenter: number,
  documentHeight: number,
): DocumentFit {
  const bandTop = captionBottom + WIDE_CAPTION_GAP;
  const bandBottom = stageHeight - WIDE_BOTTOM_GAP;
  if (documentHeight <= 0) {
    return { scale: 1, offsetY: 0 };
  }
  const scale = Math.min(1, Math.max(MIN_WIDE_DOCUMENT_SCALE, (bandBottom - bandTop) / documentHeight));
  return { scale, offsetY: Math.max(0, bandTop + (documentHeight * scale) / 2 - documentCenter) };
}

export function sequenceFrame(progress: number, layout: SequenceLayout): SequenceFrame {
  const focus = eased(progress, [0.04, 0.24]);
  const slide = eased(progress, [0.47, 0.58]);
  const heroOut = eased(progress, [0.015, 0.09]);
  const captionOpacities = CAPTION_WINDOWS.map(([start, end]) =>
    Math.min(progressIn(progress, [start - CAPTION_FADE, start]), 1 - progressIn(progress, [end - CAPTION_FADE, end])),
  );
  const activeStep = CAPTION_WINDOWS.findIndex(
    ([start, end]) => progress >= start - CAPTION_FADE && progress < end - CAPTION_FADE,
  );

  return {
    heroOpacity: 1 - heroOut,
    heroLift: heroOut,
    documentPose: documentPose(focus, slide, layout),
    documentLift: focus * (1 - 0.6 * slide),
    backSheetsSpread: eased(progress, [0.08, 0.3]),
    backSheetsOpacity: 1 - progressIn(progress, [0.16, 0.3]),
    captionOpacities,
    activeStep: Math.max(0, activeStep),
    highlights: [eased(progress, [0.29, 0.36]), eased(progress, [0.35, 0.45])],
    dim: progressIn(progress, [0.3, 0.42]),
    sourceBadge: progressIn(progress, [0.3, 0.34]),
    termFlight: eased(progress, [0.52, 0.61]),
    noticeFlight: eased(progress, [0.64, 0.735]),
    axis: eased(progress, [0.6, 0.67]),
    startMark: progressIn(progress, [0.61, 0.64]),
    endMark: progressIn(progress, [0.64, 0.67]),
    noticeBar: eased(progress, [0.73, 0.76]),
    pin: eased(progress, [0.75, 0.8]),
    pinLabel: progressIn(progress, [0.78, 0.81]),
    weekendNote: progressIn(progress, [0.79, 0.83]),
    card: eased(progress, [0.81, 0.89]),
    wire: eased(progress, [0.87, 0.96]),
  };
}
