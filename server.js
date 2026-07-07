import "dotenv/config";
import express from "express";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

import { parsePrompt } from "./src/parser.js";
import { enrichTask, executeTask } from "./src/orchestrator.js";

const __dirname = dirname(fileURLToPath(import.meta.url));
const app = express();
app.use(express.json({ limit: "1mb" }));
app.use(express.static(join(__dirname, "public")));

/** Which integrations have real credentials configured. */
function integrationStatus() {
  return {
    parser: Boolean(process.env.ANTHROPIC_API_KEY),
    sms: Boolean(
      process.env.TWILIO_ACCOUNT_SID &&
        process.env.TWILIO_AUTH_TOKEN &&
        process.env.TWILIO_FROM_NUMBER
    ),
    google: Boolean(
      process.env.GOOGLE_CLIENT_ID &&
        process.env.GOOGLE_CLIENT_SECRET &&
        process.env.GOOGLE_REFRESH_TOKEN
    ),
  };
}

app.get("/api/status", (_req, res) => {
  res.json({ integrations: integrationStatus() });
});

// Parse a free-text prompt into an enriched, reviewable task plan.
app.post("/api/parse", async (req, res) => {
  const prompt = (req.body?.prompt || "").trim();
  if (!prompt) return res.status(400).json({ error: "Prompt is required." });
  try {
    const { tasks } = await parsePrompt(prompt);
    const enriched = await Promise.all(tasks.map(enrichTask));
    res.json({ tasks: enriched, integrations: integrationStatus() });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

// Execute a reviewed (possibly edited) list of tasks.
app.post("/api/execute", async (req, res) => {
  const tasks = Array.isArray(req.body?.tasks) ? req.body.tasks : null;
  if (!tasks) return res.status(400).json({ error: "tasks array is required." });
  try {
    const results = [];
    for (const task of tasks) {
      results.push(await executeTask(task));
    }
    res.json({ results });
  } catch (err) {
    res.status(500).json({ error: err.message });
  }
});

const PORT = process.env.PORT || 3000;
app.listen(PORT, () => {
  console.log(`do-this-for-me running at http://localhost:${PORT}`);
  const s = integrationStatus();
  console.log(
    `Integrations — parser:${s.parser ? "on" : "off"} sms:${
      s.sms ? "on" : "off"
    } google:${s.google ? "on" : "off"}`
  );
});

export default app;
