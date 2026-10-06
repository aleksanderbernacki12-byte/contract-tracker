type TimelineWindow = { start: number; length: number };

const HERO_FADE_RATE = 7;
const CAMERA_SETTLE: TimelineWindow = { start: 0, length: 0.3 };
const CAPTION_IN: TimelineWindow = { start: 0.1, length: 0.06 };
const HIGHLIGHT = { start: 0.3, stagger: 0.045, length: 0.12 };
const TAGS_IN = { start: 0.5, stagger: 0.03, length: 0.05 };
const TAGS_OUT: TimelineWindow = { start: 0.68, length: 0.04 };
const STACKING: TimelineWindow = { start: 0.7, length: 0.14 };
const STAMP_VISIBLE_FROM = 0.74;
const STAMP_DESCEND: TimelineWindow = { start: 0.78, length: 0.1 };
const SEAL_PRESS: TimelineWindow = { start: 0.885, length: 0.02 };
const STAMP_LIFT: TimelineWindow = { start: 0.925, length: 0.075 };
const STEP_BOUNDARIES = [0.3, 0.5, 0.7];

export const SMOOTHING = 0.075;

export function clamp01(value: number): number {
  return Math.min(1, Math.max(0, value));
}

export function easeInOutCubic(t: number): number {
  return t < 0.5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2;
}

function windowProgress(progress: number, { start, length }: TimelineWindow): number {
  return clamp01((progress - start) / length);
}

export function heroOpacity(progress: number): number {
  return 1 - clamp01(progress * HERO_FADE_RATE);
}

export function captionOpacity(progress: number): number {
  return windowProgress(progress, CAPTION_IN);
}

export function activeStep(progress: number): number {
  return STEP_BOUNDARIES.filter((boundary) => progress >= boundary).length;
}

export function cameraSettle(progress: number): number {
  return easeInOutCubic(windowProgress(progress, CAMERA_SETTLE));
}

export function highlightProgress(progress: number, sheetIndex: number): number {
  const start = HIGHLIGHT.start + sheetIndex * HIGHLIGHT.stagger;
  return easeInOutCubic(windowProgress(progress, { start, length: HIGHLIGHT.length }));
}

export function tagOpacity(progress: number, sheetIndex: number): number {
  const start = TAGS_IN.start + sheetIndex * TAGS_IN.stagger;
  return windowProgress(progress, { start, length: TAGS_IN.length }) * (1 - windowProgress(progress, TAGS_OUT));
}

export function stackingProgress(progress: number): number {
  return easeInOutCubic(windowProgress(progress, STACKING));
}

export function stampState(progress: number): { visible: boolean; descend: number; lift: number } {
  return {
    visible: progress > STAMP_VISIBLE_FROM,
    descend: easeInOutCubic(windowProgress(progress, STAMP_DESCEND)),
    lift: easeInOutCubic(windowProgress(progress, STAMP_LIFT)),
  };
}

export function sealOpacity(progress: number): number {
  return windowProgress(progress, SEAL_PRESS);
}
