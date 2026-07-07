import { google } from "googleapis";
import { getGoogleAuth } from "./google-auth.js";
import { readAttachment } from "../attachments.js";

/** Build a raw RFC-2822 MIME message (optionally multipart with attachments). */
async function buildMime({ to, subject, body, attachments }) {
  const boundary = "b_" + to.replace(/[^a-z0-9]/gi, "") + "_boundary";
  const headers = [
    `To: ${to}`,
    `Subject: ${subject || "(no subject)"}`,
    "MIME-Version: 1.0",
  ];

  if (!attachments?.length) {
    headers.push('Content-Type: text/plain; charset="UTF-8"');
    return [headers.join("\r\n"), "", body || ""].join("\r\n");
  }

  headers.push(`Content-Type: multipart/mixed; boundary="${boundary}"`);
  const parts = [
    headers.join("\r\n"),
    "",
    `--${boundary}`,
    'Content-Type: text/plain; charset="UTF-8"',
    "",
    body || "",
  ];

  for (const path of attachments) {
    const { name, mime, base64 } = await readAttachment(path);
    parts.push(
      `--${boundary}`,
      `Content-Type: ${mime}; name="${name}"`,
      "Content-Transfer-Encoding: base64",
      `Content-Disposition: attachment; filename="${name}"`,
      "",
      base64
    );
  }
  parts.push(`--${boundary}--`, "");
  return parts.join("\r\n");
}

/**
 * Send an email via the Gmail API, with optional file attachments.
 * Falls back to a dry run if Google creds are missing.
 * @param {{to:string, subject:string, body:string, attachmentPaths?:string[], attachmentNames?:string[]}} params
 * @returns {Promise<{ok:boolean, dryRun:boolean, detail:string}>}
 */
export async function sendEmail({
  to,
  subject,
  body,
  attachmentPaths = [],
  attachmentNames = [],
}) {
  if (!to) {
    return { ok: false, dryRun: false, detail: "No email address for recipient." };
  }

  const auth = getGoogleAuth();
  const attachNote = attachmentNames.length
    ? ` with ${attachmentNames.join(", ")}`
    : "";

  if (!auth) {
    return {
      ok: true,
      dryRun: true,
      detail: `Would email ${to} "${subject}"${attachNote} (Gmail not configured).`,
    };
  }

  const gmail = google.gmail({ version: "v1", auth });
  const mime = await buildMime({ to, subject, body, attachments: attachmentPaths });
  const raw = Buffer.from(mime)
    .toString("base64")
    .replace(/\+/g, "-")
    .replace(/\//g, "_")
    .replace(/=+$/, "");

  const res = await gmail.users.messages.send({
    userId: "me",
    requestBody: { raw },
  });

  return {
    ok: true,
    dryRun: false,
    detail: `Sent email to ${to}${attachNote} (id ${res.data.id}).`,
  };
}
