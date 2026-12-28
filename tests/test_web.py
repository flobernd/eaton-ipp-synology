import http.client
import http.server
import os
import pathlib
import secrets
import shutil
import ssl
import subprocess
import tempfile
import threading
import time
import unittest

from support import add_program, wait_for

PACKAGE = pathlib.Path("/src/package")
KEYS = pathlib.Path("/var/packages/eaton-ipp/target/keys")
AUTHENTICATE = pathlib.Path("/usr/syno/synoman/webman/modules/authenticate.cgi")
PORT = 4680
ORIGIN = "https://127.0.0.1:4680"
IPP_PORT = 4679
IPP_TYPE = "application/x-ipp"
IPP_BYTES = b"\xff\xfe\x00"


def setUpModule():
    for user in ("alice", "bob"):
        subprocess.run(["useradd", user], check=True)
    with open("/etc/group", "a") as groups:
        groups.write("administrators:x:5001:alice\nnas administrators:x:5002:bob\n")


def write_key(age):
    """Records a key of the given age in seconds, as open.cgi does, and returns it."""
    key = secrets.token_hex(32)
    KEYS.mkdir(parents=True, exist_ok=True)
    (KEYS / key).touch()
    created = time.time() - age
    os.utime(KEYS / key, (created, created))
    return key


def run_cgi(test, user):
    """Returns the answer of open.cgi in the DSM session of the user, or without a session for an empty name."""
    add_program(test, AUTHENTICATE, f'printf "%s" "{user}"')
    return subprocess.run([PACKAGE / "ui/open.cgi"], check=True, stdout=subprocess.PIPE, text=True).stdout


class CgiTest(unittest.TestCase):
    def setUp(self):
        shutil.rmtree(KEYS, ignore_errors=True)
        KEYS.mkdir(parents=True)

    def test_no_session_gets_no_key(self):
        self.assertIn("Status: 403", run_cgi(self, ""))
        self.assertEqual(list(KEYS.iterdir()), [])

    def test_a_user_who_is_no_administrator_gets_no_key(self):
        self.assertIn("Status: 403", run_cgi(self, "bob"))
        self.assertEqual(list(KEYS.iterdir()), [])

    def test_a_new_key_removes_the_expired_ones(self):
        expired = write_key(120)
        valid = write_key(30)
        run_cgi(self, "alice")
        self.assertFalse((KEYS / expired).exists())
        self.assertTrue((KEYS / valid).exists())


class IppHandler(http.server.BaseHTTPRequestHandler):
    """Stands in for the page of IPP and records what reaches it."""

    def do_GET(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.server.requests.append((self.command, self.path, body))
        self.send_response(203)
        self.send_header("Content-Type", IPP_TYPE)
        self.end_headers()
        self.wfile.write(IPP_BYTES)

    do_POST = do_GET

    def log_message(self, *arguments):
        pass


class WebTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        folder = tempfile.TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.certificate = f"{folder.name}/cert.pem"
        cls.certificate_key = f"{folder.name}/key.pem"
        subprocess.run(
            ["openssl", "req", "-new", "-newkey", "rsa:2048", "-nodes", "-x509", "-subj", "/CN=Eaton"]
            + ["-keyout", cls.certificate_key, "-out", cls.certificate],
            check=True,
            stderr=subprocess.DEVNULL,
        )

    def setUp(self):
        # The folder is missing after an install as well, until open.cgi gives the first key.
        shutil.rmtree(KEYS, ignore_errors=True)

        ipp = http.server.HTTPServer(("127.0.0.1", IPP_PORT), IppHandler)
        ipp.requests = self.ipp_requests = []
        thread = threading.Thread(target=ipp.serve_forever)
        thread.start()
        self.addCleanup(ipp.server_close)
        self.addCleanup(thread.join)
        self.addCleanup(ipp.shutdown)

        web = subprocess.Popen([PACKAGE / "ipp_web.py", str(PORT), self.certificate, self.certificate_key])
        self.addCleanup(web.wait)
        self.addCleanup(web.kill)
        wait_for(self.is_listening, "the web page program to listen")

    def is_listening(self):
        try:
            self.request("GET", "/key")
        except ConnectionRefusedError:
            return False
        return True

    def request(self, method, path, body=None, cookie=None, origin=ORIGIN, client="127.0.0.1"):
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        connection = http.client.HTTPSConnection(
            "127.0.0.1", PORT, context=context, timeout=10, source_address=(client, 0)
        )
        self.addCleanup(connection.close)
        headers = {}
        if method == "POST":
            headers["Origin"] = origin
        if cookie:
            headers["Cookie"] = cookie
        connection.request(method, path, body, headers)
        return connection.getresponse()

    def new_session(self, key):
        """Returns the cookie that the program gives for the key."""
        answer = self.request("POST", "/key", key)
        self.assertEqual(answer.status, 200)
        return answer.getheader("Set-Cookie").split(";")[0]

    def test_a_key_of_the_cgi_opens_the_page(self):
        key = run_cgi(self, "alice").split()[-1]
        cookie = self.new_session(key)

        answer = self.request("GET", "/page.js?version=2", cookie=cookie)

        self.assertEqual(answer.status, 203)
        self.assertEqual(answer.getheader("Content-Type"), IPP_TYPE)
        self.assertEqual(answer.read(), IPP_BYTES)
        self.assertEqual(self.ipp_requests, [("GET", "/page.js?version=2", b"")])

    def test_no_session_reaches_nothing(self):
        self.assertEqual(self.request("GET", "/").status, 403)
        self.assertEqual(self.ipp_requests, [])

    def test_an_unknown_value_is_refused(self):
        unknown = secrets.token_hex(32)
        answer = self.request("POST", "/key", unknown)
        self.assertEqual(answer.status, 403)
        self.assertIsNone(answer.getheader("Set-Cookie"))
        self.assertEqual(self.request("GET", "/", cookie=f"ipp_session={unknown}").status, 403)

        key = write_key(0)
        self.assertEqual(self.request("GET", "/", cookie=f"ipp_session={key}").status, 403)

    def test_a_session_works_from_its_own_address_alone(self):
        cookie = self.new_session(write_key(0))
        self.assertEqual(self.request("GET", "/", cookie=cookie, client="127.0.0.2").status, 403)
        self.assertEqual(self.ipp_requests, [])

    def test_a_key_works_once_and_for_one_minute(self):
        key = write_key(50)
        self.new_session(key)
        self.assertEqual(self.request("POST", "/key", key).status, 403)
        self.assertEqual(self.request("POST", "/key", write_key(70)).status, 403)

    def test_a_command_of_another_page_is_refused(self):
        cookie = self.new_session(write_key(0))

        answer = self.request("POST", "/api/request", b"command", cookie, origin="https://127.0.0.1:8443")
        self.assertEqual(answer.status, 403)
        self.assertEqual(self.ipp_requests, [])

        self.request("POST", "/api/request", b"command", cookie)
        self.assertEqual(self.ipp_requests, [("POST", "/api/request", b"command")])

    def test_a_path_is_no_key(self):
        # The path below goes through this folder, so without the folder it would name no file.
        KEYS.mkdir(parents=True)
        fresh = KEYS.parent / "fresh"
        fresh.touch()
        self.addCleanup(fresh.unlink, missing_ok=True)

        self.assertEqual(self.request("POST", "/key", "../fresh".rjust(64, "/")).status, 403)
        self.assertTrue(fresh.exists())
