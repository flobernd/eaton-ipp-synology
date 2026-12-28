import socket
import time

from support import LOW_BATTERY, ONLINE, PORT, STATUS, ProxyTest, wait_for


class InputTest(ProxyTest):
    def setUp(self):
        super().setUp()
        self.start_listening_proxy()

    def test_bare_list_and_get_get_an_error(self):
        self.assertRegex(self.client().ask(b"LIST\n"), b"^ERR ")
        self.assertRegex(self.client().ask(b"GET\n"), b"^ERR ")
        self.assertEqual(self.client().ask(STATUS), ONLINE)

    def test_each_command_of_a_packet_gets_its_answer(self):
        client = self.client()
        self.assertEqual(client.ask(b"GET VAR ups ups.mfr\n" + STATUS), b'VAR ups ups.mfr "EATON"\n')
        self.assertEqual(client.answers.readline(), ONLINE)

    def test_a_client_that_does_not_read_delays_no_status(self):
        client = self.client()
        self.assertEqual(client.ask(STATUS), ONLINE)

        stalled = self.enterContext(socket.socket())
        # A small receive buffer is full after fewer answers, so the proxy blocks sooner.
        stalled.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
        stalled.settimeout(1)
        stalled.connect(("127.0.0.1", PORT))
        deadline = time.monotonic() + 60
        with self.assertRaises(TimeoutError):
            while time.monotonic() < deadline:
                stalled.sendall(b"LIST VAR ups\n")

        self.signal_file.touch()
        wait_for(lambda: client.ask(STATUS) == LOW_BATTERY, "the status of the low battery")
