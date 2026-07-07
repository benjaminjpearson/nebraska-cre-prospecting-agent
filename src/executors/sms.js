import twilio from "twilio";

/**
 * Send an SMS via Twilio. Falls back to a dry run if Twilio creds are missing.
 * @param {{to:string, body:string}} params
 * @returns {Promise<{ok:boolean, dryRun:boolean, detail:string}>}
 */
export async function sendSms({ to, body }) {
  if (!to) {
    return { ok: false, dryRun: false, detail: "No phone number for recipient." };
  }

  const { TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_FROM_NUMBER } =
    process.env;

  if (!TWILIO_ACCOUNT_SID || !TWILIO_AUTH_TOKEN || !TWILIO_FROM_NUMBER) {
    return {
      ok: true,
      dryRun: true,
      detail: `Would text ${to}: "${body}" (Twilio not configured).`,
    };
  }

  const client = twilio(TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN);
  const msg = await client.messages.create({
    to,
    from: TWILIO_FROM_NUMBER,
    body,
  });
  return { ok: true, dryRun: false, detail: `Sent SMS (sid ${msg.sid}) to ${to}.` };
}
