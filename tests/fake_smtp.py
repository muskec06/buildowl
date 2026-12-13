"""A tiny local SMTP server for tests (no network, no TLS): records each accepted message."""

from __future__ import annotations

import socketserver
import threading
from email import message_from_bytes, policy
from email.message import EmailMessage
from types import TracebackType


class _Handler(socketserver.StreamRequestHandler):
    server: FakeSmtp._Server

    def _say(self, line: str) -> None:
        self.wfile.write(line.encode() + b"\r\n")

    def handle(self) -> None:
        self._say("220 fake ESMTP")
        rcpt: list[str] = []
        while line := self.rfile.readline():
            cmd = line.decode(errors="replace").strip()
            verb = cmd.split(" ", 1)[0].upper()
            if verb == "EHLO":
                self._say("250-fake")
                self._say("250 AUTH PLAIN LOGIN")
            elif verb == "HELO":
                self._say("250 fake")
            elif verb == "AUTH":
                self.server.owner.logins.append(cmd)
                self._say("235 ok")
            elif verb == "MAIL":
                rcpt = []
                self._say("250 ok")
            elif verb == "RCPT":
                address = cmd.split(":", 1)[1].strip().strip("<>")
                if address in self.server.owner.reject:
                    self._say("550 no such user")
                else:
                    rcpt.append(address)
                    self._say("250 ok")
            elif verb == "DATA":
                self._say("354 go")
                data = b""
                while (chunk := self.rfile.readline()) not in (b".\r\n", b""):
                    data += chunk[1:] if chunk.startswith(b"..") else chunk
                msg = message_from_bytes(data, policy=policy.default)
                assert isinstance(msg, EmailMessage)
                self.server.owner.messages.append((rcpt, msg))
                self._say("250 queued")
            elif verb == "QUIT":
                self._say("221 bye")
                return
            else:
                self._say("250 ok")


class FakeSmtp:
    class _Server(socketserver.ThreadingTCPServer):
        daemon_threads = True
        allow_reuse_address = True
        owner: FakeSmtp

    def __init__(self) -> None:
        self.messages: list[tuple[list[str], EmailMessage]] = []
        self.logins: list[str] = []
        self.reject: set[str] = set()
        self._server = self._Server(("127.0.0.1", 0), _Handler)
        self._server.owner = self
        self.port = int(self._server.server_address[1])

    def __enter__(self) -> FakeSmtp:
        threading.Thread(target=self._server.serve_forever, daemon=True).start()
        return self

    def __exit__(
        self, _t: type[BaseException] | None, _e: BaseException | None, _tb: TracebackType | None
    ) -> None:
        self._server.shutdown()
        self._server.server_close()
