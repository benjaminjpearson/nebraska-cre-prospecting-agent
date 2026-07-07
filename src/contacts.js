import { readFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const __dirname = dirname(fileURLToPath(import.meta.url));
const CONTACTS_PATH =
  process.env.CONTACTS_PATH || join(__dirname, "..", "contacts.json");

let cache = null;

async function load() {
  if (cache) return cache;
  try {
    const raw = await readFile(CONTACTS_PATH, "utf8");
    cache = JSON.parse(raw);
  } catch {
    cache = [];
  }
  return cache;
}

/**
 * Look up a contact by (case-insensitive) first name or full name.
 * @param {string} name
 * @returns {Promise<{name:string, phone?:string, email?:string}|null>}
 */
export async function resolveContact(name) {
  if (!name) return null;
  const contacts = await load();
  const needle = name.trim().toLowerCase();
  return (
    contacts.find((c) => c.name?.toLowerCase() === needle) ||
    contacts.find((c) => c.name?.toLowerCase().startsWith(needle + " ")) ||
    contacts.find((c) => c.name?.toLowerCase().split(" ")[0] === needle) ||
    null
  );
}
