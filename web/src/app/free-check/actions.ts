"use server";

import { neon } from "@neondatabase/serverless";
import { parsePilotRequest, readPilotRequestFields, type PilotRequestFields } from "@/lib/pilot-request";

export type PilotRequestState =
  | { status: "idle" | "sent" }
  | { status: "invalid" | "failed"; fields: PilotRequestFields };

export async function requestPilot(_previousState: PilotRequestState, formData: FormData): Promise<PilotRequestState> {
  // People never see the hidden field; a bot that fills it gets the same answer as a person, so it learns nothing.
  if (String(formData.get("website") ?? "") !== "") return { status: "sent" };
  const fields = readPilotRequestFields(formData);
  const parsed = parsePilotRequest(formData);
  if (!parsed.ok) return { status: "invalid", fields };

  const { email, company, checks } = parsed.request;
  try {
    const sql = neon(process.env.DATABASE_URL!);
    await sql`INSERT INTO pilot_requests (email, company, checks) VALUES (${email}, ${company}, ${checks}) ON CONFLICT (email) DO NOTHING`;
  } catch (error) {
    console.error("Could not save a pilot request", error);
    return { status: "failed", fields };
  }
  return { status: "sent" };
}
