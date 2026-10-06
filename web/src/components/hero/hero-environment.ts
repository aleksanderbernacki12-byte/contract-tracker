export type HeroMode = "animated" | "static" | "text";
export type SceneFonts = { serif: string; sans: string };

export const HEADER_HEIGHT = 72;

const REDUCED_MOTION_QUERY = "(prefers-reduced-motion: reduce)";
let webglSupport: boolean | undefined;

function supportsWebGL(): boolean {
  if (webglSupport === undefined) {
    const canvas = document.createElement("canvas");
    const context = canvas.getContext("webgl2") ?? canvas.getContext("webgl");
    webglSupport = Boolean(context);
    context?.getExtension("WEBGL_lose_context")?.loseContext();
  }
  return webglSupport;
}

export function getHeroMode(): HeroMode {
  if (!supportsWebGL()) {
    return "text";
  }
  return window.matchMedia(REDUCED_MOTION_QUERY).matches ? "static" : "animated";
}

export function getServerHeroMode(): HeroMode {
  return "animated";
}

export function subscribeToHeroMode(onChange: () => void): () => void {
  const query = window.matchMedia(REDUCED_MOTION_QUERY);
  query.addEventListener("change", onChange);
  return () => query.removeEventListener("change", onChange);
}

export function isPortraitViewport(): boolean {
  return window.innerWidth < window.innerHeight;
}

export function subscribeToViewport(onChange: () => void): () => void {
  window.addEventListener("resize", onChange);
  return () => window.removeEventListener("resize", onChange);
}

export async function loadSceneFonts(): Promise<SceneFonts> {
  const styles = getComputedStyle(document.documentElement);
  const serif = styles.getPropertyValue("--font-newsreader").trim();
  const sans = styles.getPropertyValue("--font-geist").trim();
  await Promise.all([
    document.fonts.load(`500 64px ${serif}`),
    document.fonts.load(`400 30px ${sans}`),
    document.fonts.load(`600 74px ${sans}`),
  ]);
  return { serif, sans };
}
