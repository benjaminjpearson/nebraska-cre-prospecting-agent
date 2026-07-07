import { resolveContact } from "./contacts.js";
import { findAttachments } from "./attachments.js";
import { sendSms } from "./executors/sms.js";
import { createMeeting } from "./executors/calendar.js";
import { sendEmail } from "./executors/email.js";

/**
 * Enrich a raw parsed task with everything the review UI needs: resolved
 * contact details and matched attachment files. Non-destructive — it only
 * adds fields, so the frontend can display and let the user edit them.
 */
export async function enrichTask(task) {
  const enriched = { ...task, issues: [] };

  if (task.type === "sms") {
    const contact = await resolveContact(task.recipient_name);
    enriched.contact = contact;
    enriched.to = contact?.phone || null;
    if (!contact) enriched.issues.push(`No contact found for "${task.recipient_name}".`);
    else if (!contact.phone) enriched.issues.push(`No phone number for ${contact.name}.`);
  }

  if (task.type === "meeting") {
    const contact = await resolveContact(task.attendee_name);
    enriched.contact = contact;
    enriched.attendeeEmail = contact?.email || null;
    if (task.attendee_name && !contact)
      enriched.issues.push(`No contact found for "${task.attendee_name}".`);
  }

  if (task.type === "email") {
    const contact = await resolveContact(task.email_recipient_name);
    enriched.contact = contact;
    enriched.to = contact?.email || null;
    if (!contact) enriched.issues.push(`No contact found for "${task.email_recipient_name}".`);
    else if (!contact.email) enriched.issues.push(`No email address for ${contact.name}.`);

    if (task.attachment_hint) {
      const files = await findAttachments(task.attachment_hint);
      enriched.attachments = files.map((f) => ({ name: f.name, path: f.path }));
      if (!files.length)
        enriched.issues.push(`No files matched "${task.attachment_hint}".`);
    } else {
      enriched.attachments = [];
    }
  }

  return enriched;
}

/** Execute a single enriched task and return a result record. */
export async function executeTask(task) {
  try {
    if (task.type === "sms") {
      const r = await sendSms({ to: task.to, body: task.message });
      return { ...r, type: task.type, summary: task.summary };
    }
    if (task.type === "meeting") {
      const r = await createMeeting({
        title: task.title || `Meeting with ${task.attendee_name || ""}`.trim(),
        startIso: task.start_iso,
        endIso: task.end_iso,
        attendeeEmail: task.attendeeEmail,
      });
      return { ...r, type: task.type, summary: task.summary };
    }
    if (task.type === "email") {
      const paths = (task.attachments || []).map((a) => a.path);
      const names = (task.attachments || []).map((a) => a.name);
      const r = await sendEmail({
        to: task.to,
        subject: task.subject,
        body: task.body,
        attachmentPaths: paths,
        attachmentNames: names,
      });
      return { ...r, type: task.type, summary: task.summary };
    }
    return {
      ok: false,
      dryRun: false,
      type: task.type,
      summary: task.summary,
      detail: `Unknown task type "${task.type}".`,
    };
  } catch (err) {
    return {
      ok: false,
      dryRun: false,
      type: task.type,
      summary: task.summary,
      detail: `Failed: ${err.message}`,
    };
  }
}
