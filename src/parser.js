import Anthropic from "@anthropic-ai/sdk";

const MODEL = process.env.ANTHROPIC_MODEL || "claude-opus-4-8";

/**
 * The schema Claude must fill in. One prompt can produce many tasks.
 * We keep the shape flat and explicit so the review UI and the executors
 * can both rely on it without guessing.
 */
const TASK_PLAN_TOOL = {
  name: "task_plan",
  description:
    "Break the user's request into an ordered list of concrete tasks to execute.",
  input_schema: {
    type: "object",
    properties: {
      tasks: {
        type: "array",
        items: {
          type: "object",
          properties: {
            type: {
              type: "string",
              enum: ["sms", "meeting", "email"],
              description: "Which kind of action this task is.",
            },
            summary: {
              type: "string",
              description:
                "One short human-readable line describing the task, for the review screen.",
            },
            // --- sms ---
            recipient_name: {
              type: "string",
              description:
                "The person's name exactly as written in the prompt (e.g. 'Michaela'). Used to look up their phone/email in contacts.",
            },
            message: {
              type: "string",
              description: "For sms: the exact text message body to send.",
            },
            // --- meeting ---
            attendee_name: {
              type: "string",
              description:
                "For meeting: the person's name to invite, exactly as written.",
            },
            title: {
              type: "string",
              description:
                "For meeting: a short calendar event title. Invent a sensible one if not stated (e.g. 'Meeting with Jared').",
            },
            start_iso: {
              type: "string",
              description:
                "For meeting: ISO-8601 start time resolved from the prompt using the provided current time (e.g. '2pm' -> today at 14:00 local). Include timezone offset.",
            },
            end_iso: {
              type: "string",
              description:
                "For meeting: ISO-8601 end time. Default to 30 minutes after start unless a duration is given.",
            },
            // --- email ---
            email_recipient_name: {
              type: "string",
              description:
                "For email: the person's name to email, exactly as written.",
            },
            subject: {
              type: "string",
              description: "For email: a concise subject line.",
            },
            body: {
              type: "string",
              description: "For email: the email body text.",
            },
            attachment_hint: {
              type: "string",
              description:
                "For email: a short phrase describing the file(s) to attach, e.g. 'marketing package'. Used to find matching files in the attachments folder. Omit if no attachment is requested.",
            },
          },
          required: ["type", "summary"],
        },
      },
    },
    required: ["tasks"],
  },
};

/**
 * Ask Claude to turn a free-text prompt into a structured task plan.
 * @param {string} prompt      The user's multi-sentence request.
 * @param {object} [opts]
 * @param {string} [opts.now]  ISO string for "current time" so relative times resolve.
 * @returns {Promise<{tasks: object[]}>}
 */
export async function parsePrompt(prompt, opts = {}) {
  const apiKey = process.env.ANTHROPIC_API_KEY;
  if (!apiKey) {
    throw new Error(
      "ANTHROPIC_API_KEY is not set. Add it to your .env file to enable prompt parsing."
    );
  }

  const now = opts.now || new Date().toISOString();
  const client = new Anthropic({ apiKey });

  const system = [
    "You are a task-planning engine for a personal-assistant app.",
    "Turn the user's request into a list of concrete tasks and call the `task_plan` tool.",
    "Rules:",
    "- Produce one task per distinct action. A single sentence may contain several actions.",
    "- Resolve relative times against the current time provided below. Always include a timezone offset.",
    "- Keep message/email wording faithful to what the user asked; only fix obvious grammar.",
    "- Do not invent recipients, times, or attachments that were not requested.",
    `Current time: ${now}`,
  ].join("\n");

  const res = await client.messages.create({
    model: MODEL,
    max_tokens: 2048,
    system,
    tools: [TASK_PLAN_TOOL],
    tool_choice: { type: "tool", name: "task_plan" },
    messages: [{ role: "user", content: prompt }],
  });

  const toolUse = res.content.find((c) => c.type === "tool_use");
  if (!toolUse) {
    throw new Error("Model did not return a task plan.");
  }
  const tasks = Array.isArray(toolUse.input?.tasks) ? toolUse.input.tasks : [];
  return { tasks };
}
