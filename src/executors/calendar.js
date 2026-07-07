import { google } from "googleapis";
import { getGoogleAuth } from "./google-auth.js";

/**
 * Create a Google Calendar event and invite the attendee.
 * Falls back to a dry run if Google creds are missing.
 * @param {{title:string, startIso:string, endIso:string, attendeeEmail?:string}} params
 * @returns {Promise<{ok:boolean, dryRun:boolean, detail:string}>}
 */
export async function createMeeting({ title, startIso, endIso, attendeeEmail }) {
  if (!startIso) {
    return { ok: false, dryRun: false, detail: "No start time for the meeting." };
  }

  const auth = getGoogleAuth();
  const when = new Date(startIso).toLocaleString();

  if (!auth) {
    return {
      ok: true,
      dryRun: true,
      detail: `Would schedule "${title}" at ${when}${
        attendeeEmail ? ` with ${attendeeEmail}` : ""
      } (Google Calendar not configured).`,
    };
  }

  const calendar = google.calendar({ version: "v3", auth });
  const event = {
    summary: title,
    start: { dateTime: startIso },
    end: { dateTime: endIso || startIso },
    attendees: attendeeEmail ? [{ email: attendeeEmail }] : undefined,
  };

  const res = await calendar.events.insert({
    calendarId: "primary",
    requestBody: event,
    sendUpdates: attendeeEmail ? "all" : "none",
  });

  return {
    ok: true,
    dryRun: false,
    detail: `Created calendar event "${title}" at ${when} (id ${res.data.id}).`,
  };
}
