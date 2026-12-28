#!/usr/bin/python3
"""Serves the page of IPP to the administrators of DSM.

IPP answers each request to its page without a login, but on the loopback address alone. This program gives a session to
a browser that brings a key of 'ui/open.cgi', and passes the requests of a session on to IPP.
"""

import http.client
import os
import re
import secrets
import ssl
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

KEYS = "/var/packages/eaton-ipp/target/keys"
KEY_LIFETIME = 60
SESSION_LIFETIME = 8 * 3600

OPEN_FROM_DSM = "Please open Eaton IPP from the main menu of DSM."

# 'ui/index.html' puts the key into the fragment of the address, which the browser sends to no server.
KEY_PAGE = """<!doctype html>
<meta charset="UTF-8" />
<title>Eaton Intelligent Power Protector</title>
<p id="text">Opening…</p>
<script>
  fetch("/key", { method: "POST", body: location.hash.slice(1) }).then((answer) => {
    if (answer.ok) location.replace("/");
    else document.getElementById("text").textContent = "%s";
  });
</script>
""" % OPEN_FROM_DSM

# The address of the browser and the time of the end of each session, on the monotonic clock.
sessions = {}


def take(key):
    """Removes the key, and returns whether it was a key of open.cgi younger than one minute."""
    # The value comes from a client without a session, and a path in it would name another file.
    if not re.fullmatch("[0-9a-f]{64}", key):
        return False
    file = f"{KEYS}/{key}"
    try:
        age = time.time() - os.stat(file).st_mtime
        # Of two requests with the same key, the removal succeeds for one alone.
        os.unlink(file)
    except FileNotFoundError:
        return False
    return age < KEY_LIFETIME


def new_session(address):
    """Returns the value of a new session for the address, and drops the ended ones."""
    now = time.monotonic()
    for session, (_, end) in list(sessions.items()):
        if end < now:
            # The thread of another request can drop the same session.
            sessions.pop(session, None)
    session = secrets.token_hex(32)
    sessions[session] = (address, now + SESSION_LIFETIME)
    return session


def has_session(cookies, address):
    """Returns whether the header Cookie names a session of the address that has not ended."""
    match = re.search(r"(?:^|; *)ipp_session=([0-9a-f]{64})(?:;|$)", cookies)
    if not match:
        return False
    # The browser sends the cookie to each HTTPS service under the host name of the NAS, because the port does not count
    # there. The server of such a service could use it from its own address.
    owner, end = sessions.get(match[1], (None, 0))
    return owner == address and end > time.monotonic()


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 60
    # The headers and the body of an answer go out in two writes. With Nagle's algorithm the second one waits for the
    # delayed ACK of the browser, about 40 ms.
    disable_nagle_algorithm = True

    def do_GET(self):
        if self.path == "/key":
            self.answer(200, KEY_PAGE, kind="text/html")
        else:
            self.pass_on()

    def do_POST(self):
        # 'SameSite' of the cookie lets a page of another service on the NAS through, because the port does not count
        # there. The browser names the port in the origin of a POST.
        if self.headers.get("Origin") != f"https://{self.headers.get('Host')}":
            self.answer(403, "Refused.")
        elif self.path == "/key":
            self.open_session()
        else:
            self.pass_on()

    def open_session(self):
        # The client has no session yet, so it does not choose how much the program reads.
        if self.headers.get("Content-Length") == "64" and take(self.rfile.read(64).decode("latin-1")):
            self.answer(200, "ok", cookie=new_session(self.client_address[0]))
        else:
            self.answer(403, "Refused.")

    def pass_on(self):
        if not has_session(self.headers.get("Cookie", ""), self.client_address[0]):
            self.answer(403, OPEN_FROM_DSM)
            return
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        # IPP can take 30 s to answer a command.
        ipp = http.client.HTTPConnection("127.0.0.1", 4679, timeout=45)
        # The headers of the browser stay here, because it also sends the cookies of DSM to this port.
        ipp.request(self.command, self.path, body)
        answer = ipp.getresponse()
        content = answer.read()
        self.send_response(answer.status)
        for name, value in answer.getheaders():
            if name.lower() not in ("connection", "content-length", "date", "server", "transfer-encoding"):
                self.send_header(name, value)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def answer(self, status, text, kind="text/plain", cookie=None):
        body = text.encode()
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        # A refused request can have a body that nobody read, and the next request would start with it.
        self.send_header("Connection", "close")
        if cookie:
            self.send_header("Set-Cookie", f"ipp_session={cookie}; Path=/; HttpOnly; Secure; SameSite=Strict")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *arguments):
        # Each request would otherwise add a line to the log of the unit.
        pass


port, certificate, certificate_key = sys.argv[1:]
context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
context.load_cert_chain(certificate, certificate_key)
server = ThreadingHTTPServer(("", int(port)), Handler)
# The handshake waits for the client, so it takes place in the thread of the connection.
server.socket = context.wrap_socket(server.socket, server_side=True, do_handshake_on_connect=False)
server.serve_forever()
