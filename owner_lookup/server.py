"""Local web app for the address -> owner lookup agent.

Run:
    export ANTHROPIC_API_KEY=sk-ant-...
    python -m owner_lookup.server
    # open http://127.0.0.1:5000

The browser posts an address to /lookup and reads a newline-delimited JSON
(NDJSON) stream of progress events, ending in a structured dossier.
"""

from __future__ import annotations

import json
import os

from flask import Flask, Response, render_template, request, stream_with_context

try:
    from dotenv import load_dotenv

    load_dotenv()
except Exception:  # noqa: BLE001 - dotenv is optional
    pass

from .agent import run_lookup

app = Flask(__name__)


@app.get("/")
def index():
    return render_template("index.html")


@app.post("/lookup")
def lookup():
    payload = request.get_json(silent=True) or {}
    address = (payload.get("address") or "").strip()

    @stream_with_context
    def generate():
        if not os.environ.get("ANTHROPIC_API_KEY"):
            yield _ndjson({"type": "error", "text": "ANTHROPIC_API_KEY is not set on the server."})
            return
        if not address:
            yield _ndjson({"type": "error", "text": "Please enter a property address."})
            return
        try:
            for event in run_lookup(address):
                yield _ndjson(event)
        except Exception as exc:  # noqa: BLE001 - never leak a bare 500 to the stream
            yield _ndjson({"type": "error", "text": f"Lookup failed: {exc}"})

    return Response(generate(), mimetype="application/x-ndjson")


def _ndjson(event: dict) -> str:
    return json.dumps(event) + "\n"


def main():
    host = os.environ.get("HOST", "127.0.0.1")
    port = int(os.environ.get("PORT", "5000"))
    app.run(host=host, port=port, debug=bool(os.environ.get("DEBUG")), threaded=True)


if __name__ == "__main__":
    main()
