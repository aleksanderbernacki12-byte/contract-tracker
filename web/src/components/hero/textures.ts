import * as THREE from "three";
import type { SceneFonts } from "./hero-environment";
import { SCENE_COLORS, type SheetDefinition } from "./sheets";

export const TEXTURE_WIDTH = 1024;
export const TEXTURE_HEIGHT = 1448;
export const TEXTURE_MARGIN = 96;

const LINE_WIDTHS = [0.92, 0.88, 0.95, 0.7, 0.9, 0.84, 0.93, 0.6, 0.9, 0.87, 0.94, 0.72, 0.89, 0.91, 0.66, 0.9, 0.85, 0.5];
const FIRST_LINE_Y = 330;
const LINE_SPACING = 58;
const TEXT_WIDTH = TEXTURE_WIDTH - TEXTURE_MARGIN * 2;

export type SheetTexture = {
  texture: THREE.CanvasTexture;
  highlightLineCenter: number;
  highlightLineWidth: number;
};

function createCanvas(width: number, height: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const canvas = document.createElement("canvas");
  canvas.width = width;
  canvas.height = height;
  const context = canvas.getContext("2d");
  if (!context) {
    throw new Error("Canvas 2D context is not available");
  }
  return [canvas, context];
}

function toTexture(canvas: HTMLCanvasElement): THREE.CanvasTexture {
  const texture = new THREE.CanvasTexture(canvas);
  texture.anisotropy = 8;
  texture.colorSpace = THREE.SRGBColorSpace;
  return texture;
}

export function createDocumentTexture(definition: SheetDefinition, fonts: SceneFonts): SheetTexture {
  const [canvas, context] = createCanvas(TEXTURE_WIDTH, TEXTURE_HEIGHT);
  context.fillStyle = SCENE_COLORS.sheet;
  context.fillRect(0, 0, TEXTURE_WIDTH, TEXTURE_HEIGHT);

  context.fillStyle = SCENE_COLORS.ink;
  context.font = `500 64px ${fonts.serif}`;
  context.fillText(definition.title, TEXTURE_MARGIN, 170);
  context.fillStyle = "#8b8d8a";
  context.font = `400 30px ${fonts.sans}`;
  context.fillText(definition.subtitle, TEXTURE_MARGIN, 222);
  context.fillStyle = "#e2ded4";
  context.fillRect(TEXTURE_MARGIN, 262, TEXT_WIDTH, 3);

  context.fillStyle = "#cfcbc3";
  LINE_WIDTHS.forEach((ratio, line) => {
    const y = FIRST_LINE_Y + line * LINE_SPACING;
    const width = TEXT_WIDTH * ratio;
    if (definition.invoice && line > 4 && line < 12) {
      context.fillRect(TEXTURE_MARGIN, y - 7, width * 0.55, 14);
      context.fillRect(TEXTURE_WIDTH - TEXTURE_MARGIN - 150, y - 7, 150, 14);
      return;
    }
    context.beginPath();
    context.roundRect(TEXTURE_MARGIN, y - 7, width, 14, 7);
    context.fill();
  });

  return {
    texture: toTexture(canvas),
    highlightLineCenter: FIRST_LINE_Y + definition.highlightLine * LINE_SPACING,
    highlightLineWidth: TEXT_WIDTH * LINE_WIDTHS[definition.highlightLine],
  };
}

export function createSealTexture(color: string, sansFont: string): THREE.CanvasTexture {
  const [canvas, context] = createCanvas(512, 512);
  context.strokeStyle = color;
  context.fillStyle = color;
  context.lineWidth = 16;
  context.beginPath();
  context.arc(256, 256, 228, 0, Math.PI * 2);
  context.stroke();
  context.lineWidth = 5;
  context.beginPath();
  context.arc(256, 256, 196, 0, Math.PI * 2);
  context.stroke();
  context.textAlign = "center";
  context.font = `600 74px ${sansFont}`;
  context.fillText("CHECKED", 256, 280);
  context.font = `500 26px ${sansFont}`;
  context.fillText("F O R W A R D L Y", 256, 190);
  context.fillText("EVERY FIGURE VERIFIED", 256, 345);

  context.globalCompositeOperation = "destination-out";
  for (let speck = 0; speck < 900; speck++) {
    context.globalAlpha = Math.random() * 0.6;
    context.beginPath();
    context.arc(Math.random() * 512, Math.random() * 512, Math.random() * 2.2, 0, Math.PI * 2);
    context.fill();
  }
  context.globalAlpha = 1;
  context.globalCompositeOperation = "source-over";
  return toTexture(canvas);
}
