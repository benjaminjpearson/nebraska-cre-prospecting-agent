import { google } from "googleapis";

/**
 * Build an authenticated OAuth2 client from env vars.
 *
 * Expects a refresh token you generated once via the Google OAuth consent flow:
 *   GOOGLE_CLIENT_ID
 *   GOOGLE_CLIENT_SECRET
 *   GOOGLE_REFRESH_TOKEN
 *
 * Returns null (rather than throwing) when credentials are absent, so callers
 * can fall back to a dry run instead of crashing.
 */
export function getGoogleAuth() {
  const {
    GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET,
    GOOGLE_REFRESH_TOKEN,
    GOOGLE_REDIRECT_URI,
  } = process.env;

  if (!GOOGLE_CLIENT_ID || !GOOGLE_CLIENT_SECRET || !GOOGLE_REFRESH_TOKEN) {
    return null;
  }

  const client = new google.auth.OAuth2(
    GOOGLE_CLIENT_ID,
    GOOGLE_CLIENT_SECRET,
    GOOGLE_REDIRECT_URI || "urn:ietf:wg:oauth:2.0:oob"
  );
  client.setCredentials({ refresh_token: GOOGLE_REFRESH_TOKEN });
  return client;
}
