#!/usr/bin/env python3
import http.client
import json
import logging
import os
import re
import socket
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LISTEN_ADDRESS = os.getenv("RESPONDER_ADDRESS", "0.0.0.0")
LISTEN_PORT = int(os.getenv("RESPONDER_PORT", "5000"))
DOCKER_SOCKET = os.getenv("DOCKER_SOCKET", "/var/run/docker.sock")
TARGET_CONTAINER = os.getenv("TARGET_CONTAINER", "victim-app")
TARGET_PRIORITY = "critical"
MAX_BODY_BYTES = 1024 * 1024


def env_bool(name, default=False):
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in ("1", "true", "yes", "on")


DRY_RUN = env_bool("DRY_RUN", False)
ACTION = os.getenv("RESPONDER_ACTION", "pause").strip().lower()
if ACTION not in ("pause", "stop"):
    raise SystemExit("RESPONDER_ACTION debe ser 'pause' o 'stop'")

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("responder")


class UnixHTTPConnection(http.client.HTTPConnection):
    def __init__(self, socket_path, timeout=5):
        super().__init__("localhost", timeout=timeout)
        self.socket_path = socket_path

    def connect(self):
        sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        sock.settimeout(self.timeout)
        sock.connect(self.socket_path)
        self.sock = sock


def extract_container(payload):
    output_fields = payload.get("output_fields")
    if isinstance(output_fields, dict):
        for key in ("container.name", "container_name", "container"):
            value = output_fields.get(key)
            if value:
                return str(value)

    for key in ("container.name", "container_name", "container"):
        value = payload.get(key)
        if value:
            return str(value)

    output = payload.get("output")
    if isinstance(output, str):
        match = re.search(r"container=([^\s)]+)", output)
        if match:
            return match.group(1)

    return None


def perform_container_action(container, action):
    encoded_name = urllib.parse.quote(container, safe="")
    path = f"/containers/{encoded_name}/{action}"
    connection = UnixHTTPConnection(DOCKER_SOCKET, timeout=5)

    try:
        connection.request("POST", path)
        response = connection.getresponse()
        body = response.read().decode("utf-8", "replace")
        if response.status not in (204, 304):
            raise RuntimeError(
                f"Docker API respondió {response.status}: {body.strip()}"
            )
    finally:
        connection.close()


class WebhookHandler(BaseHTTPRequestHandler):
    def _send_json(self, status, body):
        data = json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/webhook":
            self._send_json(404, {"status": "not-found"})
            return

        try:
            content_length = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            self._send_json(400, {"status": "invalid-content-length"})
            return

        if content_length <= 0 or content_length > MAX_BODY_BYTES:
            self._send_json(400, {"status": "invalid-body-size"})
            return

        try:
            payload = json.loads(self.rfile.read(content_length))
        except (json.JSONDecodeError, UnicodeDecodeError):
            self._send_json(400, {"status": "invalid-json"})
            return

        if not isinstance(payload, dict):
            self._send_json(400, {"status": "invalid-json-object"})
            return

        priority = str(payload.get("priority", "")).strip().lower()
        container = extract_container(payload)

        logger.info(
            "Evento recibido: %s", json.dumps(payload, ensure_ascii=False, sort_keys=True)
        )

        if priority != TARGET_PRIORITY or container != TARGET_CONTAINER:
            logger.info(
                "Evento ignorado: priority=%s container=%s rule=%s",
                priority,
                container,
                payload.get("rule"),
            )
            self._send_json(200, {"status": "ignored"})
            return

        logger.critical(
            "Alerta crítica para %s: rule=%s output=%s",
            TARGET_CONTAINER,
            payload.get("rule"),
            payload.get("output"),
        )

        if DRY_RUN:
            logger.info(
                "DRY_RUN activo: se omitiría la acción '%s' sobre '%s'",
                ACTION,
                TARGET_CONTAINER,
            )
            self._send_json(
                200,
                {"status": "dry-run", "action": ACTION, "container": TARGET_CONTAINER},
            )
            return

        try:
            perform_container_action(TARGET_CONTAINER, ACTION)
        except Exception as exc:
            logger.exception(
                "Error ejecutando '%s' sobre '%s'", ACTION, TARGET_CONTAINER
            )
            self._send_json(500, {"status": "error", "error": str(exc)})
            return

        logger.warning("Acción '%s' ejecutada sobre '%s'", ACTION, TARGET_CONTAINER)
        self._send_json(
            200,
            {"status": "action-taken", "action": ACTION, "container": TARGET_CONTAINER},
        )


def main():
    logger.info(
        "Responder iniciado en %s:%s (DRY_RUN=%s, acción=%s, socket=%s)",
        LISTEN_ADDRESS,
        LISTEN_PORT,
        DRY_RUN,
        ACTION,
        DOCKER_SOCKET,
    )
    server = ThreadingHTTPServer((LISTEN_ADDRESS, LISTEN_PORT), WebhookHandler)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        logger.info("Deteniendo responder")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
