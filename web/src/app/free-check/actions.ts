"use server";

import { neon } from "@neondatabase/serverless";
import { parsePilotRequest, readPilotRequestFields, type PilotRequestFields } from "@/lib/pilot-request";

export type PilotRequestState =
  | { status: "idle" | "sent" }
  | { status: "invalid" | "failed"; fields: PilotRequestFields };

export async function requestPilot(_previousState: PilotRequestState, formData: FormData): Promise<PilotRequestState> {
  const fields = readPilotRequestFields(formData);
  const parsed = parsePilotRequest(formData);
  if (!parsed.ok) return { status: "invalid", fields };

  const { email, company, checks } = parsed.request;
  try {
    const sql = neon(process.env.DATABASE_URL!);
    await sql`INSERT INTO pilot_requests (email, company, checks) VALUES (${email}, ${company}, ${checks})`;
  } catch (error) {
    console.error("Could not save a pilot request", error);
    return { status: "failed", fields };
  }
  return { status: "sent" };
}
