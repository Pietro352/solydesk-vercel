"""easyTTS: sintesi vocale (voci neurali) restituita come MP3.

POST /api/tts   body JSON: {"text": "...", "voice": "it-IT-ElsaNeural", "rate": 0}
"""
import asyncio
import json
import re
from http.server import BaseHTTPRequestHandler

import edge_tts

ALLOWED_ORIGINS = {
    "https://pietro352.github.io",
    "https://clickio.vercel.app",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
}
VOICE_RE = re.compile(r"^[a-z]{2,3}-[A-Z]{2}-[A-Za-z]+Neural$")
MAX_CHARS = 3000


async def synth(text, voice, rate):
    comm = edge_tts.Communicate(text, voice, rate=f"{rate:+d}%")
    out = bytearray()
    async for chunk in comm.stream():
        if chunk["type"] == "audio":
            out += chunk["data"]
    return bytes(out)


class handler(BaseHTTPRequestHandler):
    def _cors(self):
        origin = self.headers.get("Origin", "")
        if origin in ALLOWED_ORIGINS:
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Access-Control-Max-Age", "86400")

    def _json(self, code, message):
        body = json.dumps({"error": message}).encode()
        self.send_response(code)
        self._cors()
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            data = json.loads(self.rfile.read(min(length, 20000)) or b"{}")
        except Exception:
            return self._json(400, "Richiesta non valida")

        text = str(data.get("text", "")).strip()
        voice = str(data.get("voice", "it-IT-ElsaNeural"))
        try:
            rate = max(-50, min(100, int(data.get("rate", 0))))
        except Exception:
            rate = 0

        if not text:
            return self._json(400, "Testo vuoto")
        if len(text) > MAX_CHARS:
            return self._json(413, "Testo troppo lungo")
        if not VOICE_RE.match(voice):
            return self._json(400, "Voce non valida")

        try:
            audio = asyncio.run(synth(text, voice, rate))
        except Exception as exc:  # noqa: BLE001
            return self._json(502, "Servizio vocale non disponibile: " + type(exc).__name__)
        if not audio:
            return self._json(502, "Nessun audio generato")

        self.send_response(200)
        self._cors()
        self.send_header("Content-Type", "audio/mpeg")
        self.send_header("Content-Length", str(len(audio)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(audio)
