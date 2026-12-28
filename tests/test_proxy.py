from support import ONLINE, STATUS, ProxyTest


class InputTest(ProxyTest):
    def setUp(self):
        super().setUp()
        self.start_listening_proxy()

    def test_bare_list_and_get_get_an_error(self):
        self.assertRegex(self.client().ask(b"LIST\n"), b"^ERR ")
        self.assertRegex(self.client().ask(b"GET\n"), b"^ERR ")
        self.assertEqual(self.client().ask(STATUS), ONLINE)
