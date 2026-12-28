from support import ONLINE, STATUS, ProxyTest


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
