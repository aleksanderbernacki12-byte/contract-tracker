import { afterEach, describe, expect, it, vi } from "vitest";
import { requestPilot } from "./actions";

function formData(fields: Record<string, string | string[]>): FormData {
  const data = new FormData();
  for (const [name, value] of Object.entries(fields)) {
    for (const item of [value].flat()) data.append(name, item);
  }
  return data;
}

describe("requestPilot", () => {
  afterEach(() => {
    vi.unstubAllEnvs();
    vi.restoreAllMocks();
  });

  it("hands back what was typed when the request is invalid", async () => {
    const state = await requestPilot({ status: "idle" }, formData({ email: "anna", company: "Northwind", checks: "invoice-check" }));
    expect(state).toEqual({ status: "invalid", fields: { email: "anna", company: "Northwind", checks: ["invoice-check"] } });
  });

  it("pretends to accept a bot that filled the hidden field, without touching the database", async () => {
    vi.stubEnv("DATABASE_URL", "");
    const state = await requestPilot(
      { status: "idle" },
      formData({ email: "anna@northwind.example", company: "Northwind", checks: "invoice-check", website: "spam.example" }),
    );
    expect(state).toEqual({ status: "sent" });
  });

  it("reports a failure and keeps the fields when the database cannot be reached", async () => {
    vi.stubEnv("DATABASE_URL", "");
    const logged = vi.spyOn(console, "error").mockImplementation(() => {});
    const state = await requestPilot(
      { status: "idle" },
      formData({ email: "anna@northwind.example", company: "Northwind", checks: "invoice-check" }),
    );
    expect(state).toEqual({
      status: "failed",
      fields: { email: "anna@northwind.example", company: "Northwind", checks: ["invoice-check"] },
    });
    expect(logged).toHaveBeenCalledOnce();
  });
});
