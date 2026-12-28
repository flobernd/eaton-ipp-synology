import os
import pathlib
import subprocess
import tempfile
import unittest

SCRIPTS = pathlib.Path("/src/package/scripts")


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
