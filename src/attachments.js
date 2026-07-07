import { readdir, readFile, stat } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, join, basename } from "node:path";

const __dirname = dirname(fileURLToPath(import.meta.url));

/** The folder the app treats as "this folder" for attachments. */
export function attachmentsDir() {
  return process.env.ATTACHMENTS_DIR || join(__dirname, "..", "sample-folder");
}

/**
 * Find files in the attachments folder that plausibly match a hint like
 * "marketing package". Matches on token overlap between the hint and filename,
 * and always returns files whose name contains a hint word.
 * @param {string} hint
 * @returns {Promise<Array<{name:string, path:string}>>}
 */
export async function findAttachments(hint) {
  const dir = attachmentsDir();
  let entries;
  try {
    entries = await readdir(dir);
  } catch {
    return [];
  }

  const files = [];
  for (const name of entries) {
    const path = join(dir, name);
    try {
      const s = await stat(path);
      if (s.isFile()) files.push({ name, path });
    } catch {
      /* ignore */
    }
  }

  if (!hint) return files;

  const words = hint
    .toLowerCase()
    .split(/[^a-z0-9]+/)
    .filter((w) => w.length > 2);

  const scored = files
    .map((f) => {
      const lower = f.name.toLowerCase();
      const score = words.reduce((n, w) => n + (lower.includes(w) ? 1 : 0), 0);
      return { ...f, score };
    })
    .filter((f) => f.score > 0)
    .sort((a, b) => b.score - a.score);

  // If nothing matched the hint, fall back to every file in the folder so the
  // user still gets something to review rather than a silent empty attachment.
  return scored.length ? scored : files;
}

/** Read a file as a base64 string plus a guessed MIME type. */
export async function readAttachment(path) {
  const data = await readFile(path);
  const name = basename(path);
  const ext = name.split(".").pop()?.toLowerCase();
  const mime =
    {
      pdf: "application/pdf",
      png: "image/png",
      jpg: "image/jpeg",
      jpeg: "image/jpeg",
      txt: "text/plain",
      md: "text/markdown",
      csv: "text/csv",
      docx: "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
      pptx: "application/vnd.openxmlformats-officedocument.presentationml.presentation",
      zip: "application/zip",
    }[ext] || "application/octet-stream";
  return { name, mime, base64: data.toString("base64") };
}
