import configparser
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

from support import ProxyTest, add_program, wait_for

PACKAGE = pathlib.Path("/src/package")
SCRIPTS = PACKAGE / "scripts"
PROXY_UNIT = PACKAGE / "conf/systemd/pkguser-ipp-nut.service"
TARGET = pathlib.Path("/var/packages/eaton-ipp/target")
DSM_PROGRAMS = pathlib.Path("/usr/syno/bin")


def unpack_package(folder):
    """Puts the files that the scripts need into the folder, as DSM does before it runs postinst."""
    shutil.copytree(PACKAGE / "bin", folder / "bin")


def run_script(name, package, *arguments, upgrade_folder="", check=True):
    """Returns the exit status, which has to be 0 unless check is false."""
    environment = {
        **os.environ,
        "SYNOPKG_PKGDEST": str(package),
        "SYNOPKG_TEMP_UPGRADE_FOLDER": str(upgrade_folder),
    }
    process = subprocess.run([SCRIPTS / name, *arguments], env=environment, capture_output=True, text=True)
    if check and process.returncode != 0:
        raise AssertionError(f"{name} ended with {process.returncode}: {process.stderr}")
    return process.returncode


def run_action(package, action):
    """Calls the action script as IPP does."""
    subprocess.run([package / "bin/action.sh"], env={**os.environ, "action": action}, check=True)


class ActionTest(unittest.TestCase):
    def setUp(self):
        self.folder = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.signal_file = self.folder / "lb_timestamp"
        unpack_package(self.folder)

    def test_a_hibernation_signals_as_well(self):
        run_action(self.folder, "hibernate")
        self.assertTrue(self.signal_file.exists())

    def test_another_action_is_no_signal(self):
        run_action(self.folder, "event")
        run_action(self.folder, "none")
        self.assertFalse(self.signal_file.exists())


class UpgradeTest(unittest.TestCase):
    def package(self):
        folder = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        unpack_package(folder)
        run_script("postinst", folder)
        return folder

    def mode(self, file):
        return oct(file.stat().st_mode & 0o777)

    def upgrade(self, old):
        """Returns the package folder after an upgrade from the old one."""
        upgrade_folder = self.enterContext(tempfile.TemporaryDirectory())
        run_script("preupgrade", old, upgrade_folder=upgrade_folder)
        new = self.package()
        run_script("postupgrade", new, upgrade_folder=upgrade_folder)
        return new

    def test_an_upgrade_keeps_the_state_of_ipp(self):
        old = self.package()
        settings = '{"protection": {"powerSource": "0123456789"}}'
        (old / "data/config.json").write_text(settings)

        new = self.upgrade(old)

        self.assertEqual((new / "data/config.json").read_text(), settings)
        self.assertEqual(self.mode(new / "data"), "0o700")
        self.assertEqual(self.mode(new / "data/config.json"), "0o600")

    def test_an_upgrade_from_ipp_1_75_keeps_the_certificate_alone(self):
        old = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        for name in ("bin", "configs/actions", "db"):
            (old / name).mkdir(parents=True)
        (old / "bin/cert.pem").write_text("old certificate")
        (old / "bin/key.pem").write_text("old key")
        (old / "configs/config.js").write_text("cfg =\n{}\n")
        (old / "configs/actions/synopoweroff").touch()
        (old / "db/events").touch()

        new = self.upgrade(old)

        self.assertEqual((new / "bin/cert.pem").read_text(), "old certificate")
        self.assertEqual((new / "bin/key.pem").read_text(), "old key")
        self.assertFalse((new / "configs").exists())
        self.assertFalse((new / "db").exists())


class StartTest(unittest.TestCase):
    def setUp(self):
        self.folder = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.record = self.folder / "record"
        unpack_package(self.folder)
        run_script("postinst", self.folder)

    def add_dsm_program(self, name, text):
        add_program(self, DSM_PROGRAMS / name, text)

    def count_warnings(self):
        """Returns the number of notifications of one start."""
        self.record.write_text("")
        run_script("start-stop-status", self.folder, "start")
        return len(self.record.read_text().splitlines())

    def test_a_start_clears_the_signal_before_it_starts_a_unit(self):
        signal_file = self.folder / "lb_timestamp"
        signal_file.touch()
        self.add_dsm_program(
            "synosystemctl",
            f'if [ -e "{signal_file}" ]; then echo present; else echo gone; fi >> "{self.record}"',
        )
        run_script("start-stop-status", self.folder, "start")
        self.assertEqual(self.record.read_text().splitlines()[0], "gone")

    def test_a_failing_notification_keeps_no_unit_from_starting(self):
        self.add_dsm_program("synodsmnotify", "exit 1")
        self.add_dsm_program("synosystemctl", f'echo "$@" >> "{self.record}"')
        run_script("start-stop-status", self.folder, "start")
        calls = self.record.read_text().splitlines()
        self.assertIn("start pkguser-ipp.service", calls)
        self.assertIn("start pkguser-ipp-nut.service", calls)
        self.assertIn("start pkguser-ipp-web.service", calls)

    def test_the_warning_follows_the_settings(self):
        self.add_dsm_program("synodsmnotify", f'echo warning >> "{self.record}"')
        self.add_dsm_program("synosystemctl", "exit 0")
        self.assertEqual(self.count_warnings(), 1)

        config = self.folder / "data/config.json"
        config.write_text('{"i18n": {"localization": "en"}}')
        self.assertEqual(self.count_warnings(), 1)

        config.write_text('{"protection": {"powerSource": "0123456789"}}')
        self.assertEqual(self.count_warnings(), 0)

        config.write_text('{"protection": {"powerSource": "0123456789", "shutdownType": "none"}}')
        self.assertEqual(self.count_warnings(), 1)

    def test_the_status_shows_a_dead_proxy(self):
        self.add_dsm_program("synosystemctl", "echo active")
        run_script("start-stop-status", self.folder, "status")

        self.add_dsm_program(
            "synosystemctl",
            'case "$2" in pkguser-ipp-nut.service) echo failed ;; *) echo active ;; esac',
        )
        self.assertGreater(run_script("start-stop-status", self.folder, "status", check=False), 0)


class ShutdownTest(ProxyTest):
    def test_the_action_script_shuts_a_nut_client_down(self):
        self.addCleanup(shutil.rmtree, TARGET)
        unpack_package(TARGET)

        unit = configparser.ConfigParser()
        unit.read_string(PROXY_UNIT.read_text())
        # systemd starts a unit without WorkingDirectory= in the home folder of the package user. The folder of the test
        # stands in for that one.
        self.folder = pathlib.Path(unit.get("Service", "WorkingDirectory", fallback=self.folder))
        self.start_listening_proxy()

        client_folder = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        marker = client_folder / "marker"
        log = client_folder / "log"
        # A secondary waits HOSTSYNC seconds before it acts on a low battery, 15 by default.
        (client_folder / "upsmon.conf").write_text(
            "MONITOR ups@127.0.0.1 1 monuser secret secondary\n"
            f'SHUTDOWNCMD "touch {marker}"\n'
            "POLLFREQ 1\n"
            "POLLFREQALERT 1\n"
            "HOSTSYNC 1\n"
            "FINALDELAY 0\n"
        )
        # Debian's /usr/sbin/upsmon starts nothing without a configured NUT service.
        with log.open("w") as output:
            upsmon = subprocess.Popen(
                ["/lib/nut/upsmon", "-F", "-p", "-DD"],
                env={**os.environ, "NUT_CONFPATH": str(client_folder)},
                stdout=output,
                stderr=subprocess.STDOUT,
            )
        self.addCleanup(upsmon.wait)
        self.addCleanup(upsmon.kill)

        wait_for(lambda: "[OL]" in log.read_text(), "upsmon to read the status")
        self.assertFalse(marker.exists())
        run_action(TARGET, "shutdown")
        wait_for(marker.exists, "the shutdown command")
