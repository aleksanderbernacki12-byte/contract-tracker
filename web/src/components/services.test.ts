import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { SERVICES } from "./services";

const appDirectory = fileURLToPath(new URL("../app", import.meta.url));

describe("Services menu", () => {
  it("links only to pages that exist", () => {
    const missingPages = SERVICES.flatMap((service) =>
      service.href !== null && !existsSync(`${appDirectory}${service.href}/page.tsx`) ? [service.href] : [],
    );
    expect(missingPages).toEqual([]);
  });
});
