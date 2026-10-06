export type Pose = { x: number; y: number; z: number; rotationY: number };

export type SheetDefinition = {
  title: string;
  subtitle: string;
  invoice: boolean;
  fan: Pose;
  portraitFan: Pose;
  stack: Pose;
  phase: number;
  highlightLine: number;
  tag: { reference: string; text: string; side: "left" | "right" };
};

export const SHEET_WIDTH = 2.4;
export const SHEET_DEPTH = 3.39;
export const SHEET_THICKNESS = 0.022;

export const SCENE_COLORS = {
  paper: "#f3f0e8",
  ink: "#17191e",
  seal: "#1f2a5c",
  highlight: "#f2c94c",
  sheet: "#fbfaf6",
  sheetSide: "#f4f2ec",
  wood: "#3b2d23",
} as const;

export const SHEETS: readonly SheetDefinition[] = [
  {
    title: "Invoice 4471",
    subtitle: "Northwind Facilities · March 2026",
    invoice: true,
    fan: { x: -2.85, y: 0.25, z: 0.35, rotationY: 0.12 },
    portraitFan: { x: -1.05, y: 0.35, z: 0.85, rotationY: 0.18 },
    stack: { x: 0.06, y: 0, z: 0.05, rotationY: 0.05 },
    phase: 0.4,
    highlightLine: 8,
    tag: { reference: "§6", text: "Price +6.1 % · contract caps it at 3 %", side: "right" },
  },
  {
    title: "Customer Agreement",
    subtitle: "Linden Retail · signed 2024",
    invoice: false,
    fan: { x: 2.85, y: 0.25, z: 0.35, rotationY: -0.12 },
    portraitFan: { x: 1.05, y: 0.4, z: 0.85, rotationY: -0.18 },
    stack: { x: -0.05, y: 0.03, z: -0.03, rotationY: -0.04 },
    phase: 2.1,
    highlightLine: 10,
    tag: { reference: "§5", text: "CPI increase allowed · not yet invoiced", side: "left" },
  },
  {
    title: "Service Agreement",
    subtitle: "Northwind Facilities · signed Dec 2025",
    invoice: false,
    fan: { x: 0, y: 0.55, z: -0.35, rotationY: 0 },
    portraitFan: { x: 0, y: 0.05, z: -1.45, rotationY: 0 },
    stack: { x: 0, y: 0.06, z: 0, rotationY: 0 },
    phase: 4.3,
    highlightLine: 5,
    tag: { reference: "§4.2", text: "Give notice by 29 Sep 2028", side: "right" },
  },
];
