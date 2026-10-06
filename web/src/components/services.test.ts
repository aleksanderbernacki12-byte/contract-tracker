import { existsSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { describe, expect, it } from "vitest";
import { FOOTER_LINKS, PRIMARY_LINKS, SERVICES } from "./services";

const appDirectory = fileURLToPath(new URL("../app", import.meta.url));

function missingPages(hrefs: readonly string[]): string[] {
  return hrefs.filter((href) => !existsSync(`${appDirectory}${href}/page.tsx`));
}

describe("site navigation", () => {
  it("links only to service pages that exist", () => {
    const serviceHrefs = SERVICES.flatMap((service) => (service.href === null ? [] : [service.href]));
    expect(missingPages(serviceHrefs)).toEqual([]);
  });

  it("links only to header and footer pages that exist", () => {
    const linkHrefs = [...PRIMARY_LINKS, ...FOOTER_LINKS].map((link) => link.href);
    expect(missingPages(linkHrefs)).toEqual([]);
  });
});
