import os
import pathlib
import subprocess
import tempfile
import unittest

from support import ProxyTest, wait_for

SCRIPTS = pathlib.Path("/src/package/scripts")
DSM_PROGRAMS = pathlib.Path("/usr/syno/bin")


def unpack_package(folder):
    """Creates the folders that the scripts expect in a package."""
    for name in ("bin", "configs/actions", "db"):
        (folder / name).mkdir(parents=True)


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


class UpgradeTest(unittest.TestCase):
    def package(self):
        folder = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        unpack_package(folder)
        run_script("postinst", folder)
        return folder

    def mode(self, file):
        return oct(file.stat().st_mode & 0o777)

    def test_an_install_keeps_the_passwords_of_ipp_private(self):
        self.assertEqual(self.mode(self.package() / "configs/config.js"), "0o600")

    def test_an_upgrade_keeps_the_settings_and_takes_the_new_signal_script(self):
        old = self.package()
        settings = 'cfg =\n{ "language": "de" }\n'
        (old / "configs/config.js").write_text(settings)
        (old / "configs/config.js").chmod(0o644)
        (old / "configs/actions/signal_lb.sh").write_text(f'#!/bin/bash\ntouch "{old}/other_signal"\n')
        upgrade_folder = self.enterContext(tempfile.TemporaryDirectory())
        run_script("preupgrade", old, upgrade_folder=upgrade_folder)

        new = self.package()
        run_script("postupgrade", new, upgrade_folder=upgrade_folder)

        self.assertEqual((new / "configs/config.js").read_text(), settings)
        self.assertEqual(self.mode(new / "configs/config.js"), "0o600")
        subprocess.run([new / "configs/actions/signal_lb.sh"], check=True)
        self.assertTrue((new / "lb_timestamp").exists())


class StartTest(unittest.TestCase):
    def setUp(self):
        self.folder = pathlib.Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.record = self.folder / "record"
        unpack_package(self.folder)
        run_script("postinst", self.folder)

    def add_dsm_program(self, name, text):
        DSM_PROGRAMS.mkdir(parents=True, exist_ok=True)
        program = DSM_PROGRAMS / name
        program.write_text(f"#!/bin/sh\n{text}\n")
        program.chmod(0o755)
        self.addCleanup(program.unlink, missing_ok=True)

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
        config = self.folder / "configs/config.js"
        config.write_text(config.read_text().replace("signal_lb.sh", "other.sh"))
        self.add_dsm_program("synodsmnotify", "exit 1")
        self.add_dsm_program("synosystemctl", f'echo "$@" >> "{self.record}"')
        run_script("start-stop-status", self.folder, "start")
        calls = self.record.read_text().splitlines()
        self.assertIn("start pkguser-ipp.service", calls)
        self.assertIn("start pkguser-ipp-nut.service", calls)

    def test_the_status_shows_a_dead_proxy(self):
        self.add_dsm_program("synosystemctl", "echo active")
        run_script("start-stop-status", self.folder, "status")

        self.add_dsm_program(
            "synosystemctl",
            'case "$2" in pkguser-ipp-nut.service) echo failed ;; *) echo active ;; esac',
        )
        self.assertGreater(run_script("start-stop-status", self.folder, "status", check=False), 0)


class ShutdownTest(ProxyTest):
    def test_the_signal_script_shuts_a_nut_client_down(self):
        unpack_package(self.folder)
        run_script("postinst", self.folder)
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
        subprocess.run([self.folder / "configs/actions/signal_lb.sh"], check=True)
        wait_for(marker.exists, "the shutdown command")
