from __future__ import annotations

import json
import os
import re
import smtplib
import ssl
from email.message import EmailMessage
from http.server import BaseHTTPRequestHandler
from typing import Any
from urllib.parse import parse_qs


EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ContactError(Exception):
    status_code = 400


class ValidationError(ContactError):
    status_code = 400


class ConfigError(ContactError):
    status_code = 500


def _first(value: Any) -> str:
    if isinstance(value, list):
        return str(value[0]).strip() if value else ""
    return str(value).strip() if value is not None else ""


def parse_payload(raw: bytes, content_type: str) -> dict[str, str]:
    if "application/json" in content_type:
        payload = json.loads(raw.decode("utf-8") or "{}")
    else:
        payload = parse_qs(raw.decode("utf-8"))

    name = _first(payload.get("name") or payload.get("form_fields[name]"))
    email = _first(payload.get("email") or payload.get("form_fields[email]"))
    message = _first(payload.get("message") or payload.get("form_fields[message]"))
    page = _first(payload.get("page") or payload.get("referer_title"))
    page_url = _first(payload.get("page_url"))

    if not email:
        raise ValidationError("E-Mail is required.")
    if not EMAIL_RE.match(email):
        raise ValidationError("E-Mail is invalid.")
    if not message:
        raise ValidationError("Message is required.")

    return {
        "name": name,
        "email": email,
        "message": message,
        "page": page,
        "page_url": page_url,
    }


def send_contact_email(data: dict[str, str]) -> None:
    host = os.getenv("SMTP_HOST", "").strip()
    if not host:
        raise ConfigError("SMTP_HOST is not configured.")

    port = int(os.getenv("SMTP_PORT", "465"))
    username = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASS", "").strip()
    secure = os.getenv("SMTP_SECURE", "ssl").strip().lower()
    timeout = int(os.getenv("SMTP_TIMEOUT", "20"))

    recipients = [x.strip() for x in os.getenv("CONTACT_TO", "info@chinacenter.at").split(",") if x.strip()]
    if not recipients:
        raise ConfigError("CONTACT_TO is not configured.")

    from_addr = os.getenv("CONTACT_FROM", "").strip() or username or recipients[0]

    msg = EmailMessage()
    sender_name = data["name"] or "Website Kontakt"
    msg["Subject"] = f"[chinacenter.at] Neue Nachricht von {sender_name}"
    msg["From"] = from_addr
    msg["To"] = ", ".join(recipients)
    msg["Reply-To"] = data["email"]
    msg.set_content(
        "\n".join(
            [
                f"Name: {data['name'] or '-'}",
                f"E-Mail: {data['email']}",
                f"Seite: {data['page'] or '-'}",
                f"URL: {data['page_url'] or '-'}",
                "",
                "Nachricht:",
                data["message"],
            ]
        )
    )

    context = ssl.create_default_context()

    if secure in {"ssl", "smtps"}:
        with smtplib.SMTP_SSL(host, port, timeout=timeout, context=context) as server:
            if username:
                server.login(username, password)
            server.send_message(msg)
        return

    with smtplib.SMTP(host, port, timeout=timeout) as server:
        if secure in {"starttls", "tls"}:
            server.starttls(context=context)
        if username:
            server.login(username, password)
        server.send_message(msg)


class handler(BaseHTTPRequestHandler):
    def _send_json(self, status_code: int, payload: dict[str, Any]) -> None:
        encoded = json.dumps(payload).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(encoded)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(encoded)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_POST(self) -> None:
        try:
            content_length = int(self.headers.get("Content-Length", "0"))
            content_type = self.headers.get("Content-Type", "")
            raw = self.rfile.read(content_length)
            data = parse_payload(raw, content_type)
            send_contact_email(data)
            self._send_json(200, {"ok": True})
        except ContactError as exc:
            self._send_json(exc.status_code, {"ok": False, "error": str(exc)})
        except Exception:
            self._send_json(500, {"ok": False, "error": "Unexpected server error."})
