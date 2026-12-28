import pathlib
import shutil
import socket
import subprocess
import tempfile
import time
import unittest

BUILT_PROXY = "/tmp/build/ipp_nut_proxy"
PORT = 3493
STATUS = b"GET VAR ups ups.status\n"
ONLINE = b'VAR ups ups.status "OL"\n'
LOW_BATTERY = b'VAR ups ups.status "OB LB"\n'


def wait_for(condition, what, timeout=10):
    deadline = time.monotonic() + timeout
    while not condition():
        if time.monotonic() > deadline:
            raise AssertionError(f"Waited {timeout} s for {what}")
        time.sleep(0.05)


def add_program(test, file, text):
    """Writes a shell script as a stand-in for a program of DSM, for one test."""
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(f"#!/bin/sh\n{text}\n")
    file.chmod(0o755)
    # A test can write one program twice.
    test.addCleanup(file.unlink, missing_ok=True)


class Client:
    def __init__(self, address="127.0.0.1"):
        self.connection = socket.create_connection((address, PORT), timeout=10)
        self.answers = self.connection.makefile("rb")

    def ask(self, request):
        """Returns the first line of the answer, b"" when the proxy closes or resets the connection."""
        # A timeout is no ConnectionError, so a proxy that hangs does not pass for one that closes.
        try:
            self.connection.sendall(request)
            return self.answers.readline()
        except ConnectionError:
            return b""

    def close(self):
        self.answers.close()
        self.connection.close()


class ProxyTest(unittest.TestCase):
    def setUp(self):
        # The proxy looks for the signal file in the folder of its executable, so each test gets a copy of its own.
        self.folder = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.signal_file = self.folder / "lb_timestamp"

    def start_proxy(self):
        executable = shutil.copy(BUILT_PROXY, self.folder)
        proxy = subprocess.Popen([executable])
        self.addCleanup(self.stop_proxy, proxy)
        return proxy

    def start_listening_proxy(self):
        proxy = self.start_proxy()
        wait_for(self.is_listening, "the proxy to listen")
        return proxy

    def is_listening(self):
        try:
            Client().close()
        except ConnectionRefusedError:
            return False
        return True

    def stop_proxy(self, proxy):
        proxy.kill()
        proxy.wait()

    def client(self, address="127.0.0.1"):
        client = Client(address)
        self.addCleanup(client.close)
        return client
