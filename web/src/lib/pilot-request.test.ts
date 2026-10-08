import { describe, expect, it } from "vitest";
import { parsePilotRequest } from "./pilot-request";

function formData(fields: Record<string, string | string[]>): FormData {
  const data = new FormData();
  for (const [name, value] of Object.entries(fields)) {
    for (const item of [value].flat()) data.append(name, item);
  }
  return data;
}

describe("parsePilotRequest", () => {
  it("accepts a work email, a company and known checks", () => {
    const result = parsePilotRequest(
      formData({ email: "  Anna@Northwind.example ", company: " Northwind ", checks: ["contract-deadlines", "invoice-check"] }),
    );
    expect(result).toEqual({
      ok: true,
      request: { email: "anna@northwind.example", company: "Northwind", checks: ["contract-deadlines", "invoice-check"] },
    });
  });

  it("rejects an address without a domain", () => {
    expect(parsePilotRequest(formData({ email: "anna", company: "Northwind", checks: "invoice-check" })).ok).toBe(false);
  });

  it("rejects a missing company", () => {
    expect(parsePilotRequest(formData({ email: "anna@northwind.example", company: "  ", checks: "invoice-check" })).ok).toBe(false);
  });

  it("rejects overlong fields", () => {
    const longCompany = "N".repeat(201);
    expect(parsePilotRequest(formData({ email: "anna@northwind.example", company: longCompany, checks: "invoice-check" })).ok).toBe(false);
  });

  it("rejects a request with no checks", () => {
    expect(parsePilotRequest(formData({ email: "anna@northwind.example", company: "Northwind" })).ok).toBe(false);
  });

  it("rejects unknown checks instead of storing them", () => {
    const result = parsePilotRequest(formData({ email: "anna@northwind.example", company: "Northwind", checks: ["invoice-check", "drop table"] }));
    expect(result.ok).toBe(false);
  });

  it("stores each check once", () => {
    const result = parsePilotRequest(formData({ email: "anna@northwind.example", company: "Northwind", checks: ["invoice-check", "invoice-check"] }));
    expect(result.ok && result.request.checks).toEqual(["invoice-check"]);
  });
});
