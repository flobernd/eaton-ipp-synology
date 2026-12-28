import os
import socket
import subprocess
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


class PeerTest(ProxyTest):
    def setUp(self):
        super().setUp()
        self.nas = self.enterContext(open("/proc/self/ns/net"))
        os.unshare(os.CLONE_NEWNET)
        self.other = self.enterContext(open("/proc/self/ns/net"))
        os.setns(self.nas)

        # `ip netns` needs a mount, which Docker's AppArmor profile denies, so a path names the other namespace.
        other = f"/proc/{os.getpid()}/fd/{self.other.fileno()}"
        self.ip("link", "add", "nas", "type", "veth", "peer", "name", "other", "netns", other)
        self.addCleanup(self.ip, "link", "delete", "nas")
        self.ip("address", "add", "192.0.2.1/24", "dev", "nas")
        self.ip("address", "add", "192.0.2.2/24", "dev", "nas")
        self.ip("link", "set", "nas", "up")
        os.setns(self.other)
        self.ip("address", "add", "192.0.2.3/24", "dev", "other")
        self.ip("link", "set", "other", "up")
        os.setns(self.nas)

        self.start_listening_proxy()

    def ip(self, *arguments):
        subprocess.run(["ip", *arguments], check=True)

    def test_a_second_address_of_the_host_is_served(self):
        self.assertEqual(self.client("192.0.2.2").ask(STATUS), ONLINE)

    def test_another_host_gets_no_answer(self):
        # A socket stays in the namespace in which it was created.
        os.setns(self.other)
        client = self.client("192.0.2.1")
        os.setns(self.nas)
        self.assertEqual(client.ask(STATUS), b"")


class SignalTest(ProxyTest):
    def test_a_signal_survives_a_restart(self):
        proxy = self.start_listening_proxy()
        client = self.client()
        self.signal_file.touch()
        wait_for(lambda: client.ask(STATUS) == LOW_BATTERY, "the status of the low battery")

        self.stop_proxy(proxy)
        self.start_listening_proxy()
        self.assertEqual(self.client().ask(STATUS), LOW_BATTERY)

    def test_a_folder_that_cannot_be_watched_ends_the_proxy(self):
        # The user can enter the folder and run the proxy, but the kernel grants a watch on a readable folder alone.
        self.folder.chmod(0o711)
        proxy = self.start_proxy(user="nobody", group="nogroup", extra_groups=[])
        # A death by a signal gives a negative number.
        self.assertGreater(proxy.wait(timeout=10), 0)
