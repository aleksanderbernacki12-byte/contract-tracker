"use server";

import { neon } from "@neondatabase/serverless";
import { parsePilotRequest } from "@/lib/pilot-request";

export type PilotRequestState = { status: "idle" | "sent" | "invalid" };

export async function requestPilot(_previousState: PilotRequestState, formData: FormData): Promise<PilotRequestState> {
  const parsed = parsePilotRequest(formData);
  if (!parsed.ok) return { status: "invalid" };

  const { email, company, checks } = parsed.request;
  const sql = neon(process.env.DATABASE_URL!);
  await sql`INSERT INTO pilot_requests (email, company, checks) VALUES (${email}, ${company}, ${checks})`;
  return { status: "sent" };
}
