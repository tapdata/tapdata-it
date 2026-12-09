"""Exercise the sidecar scripts without opening a real VPN or changing routes."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2] / "deploy/k3s/runner-it/zos"


class ZosVpnTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.env = dict(os.environ, PATH=str(self.root) + os.pathsep + os.environ["PATH"],
                        TUNDEV="zosvpn0", INTERNAL_IP4_ADDRESS="172.28.1.1")
        for name in ("openssl", "openconnect", "ip"):
            cmd = self.root / name
            cmd.write_text('#!/bin/sh\necho "$@"\n')
            cmd.chmod(0o755)

    def run_script(self, name, **env):
        script = (ROOT / name).read_text().replace("/signal/", str(self.root) + "/").replace(
            "/run/vpn/", str(self.root) + "/")
        return subprocess.run(["sh", "-c", script], env={**self.env, **env},
                              capture_output=True, text=True, timeout=3)

    def test_pins_one_leased_host_across_reconnects(self):
        for host in ("172.19.9.1", "172.19.9.42", "172.19.9.254"):
            (self.root / "endpoint").write_text(host + "\n")
            self.assertEqual(0, self.run_script("vpn.sh").returncode)
            (self.root / "endpoint").write_text("172.19.9.10\n")
            for reason in ("connect", "reconnect"):
                result = self.run_script("routes.sh", reason=reason)
                self.assertEqual(0, result.returncode)
                self.assertEqual(["route replace " + host + "/32 dev zosvpn0"],
                                 [line for line in result.stdout.splitlines() if line.startswith("route")])

    def test_invalid_destination_never_starts_vpn(self):
        for host in ("", "172.19.9.0", "172.19.9.255", "172.19.9.999", "172.19.9.02",
                     "172.19.9.1/24", "172.19.8.1", "localhost"):
            (self.root / "endpoint").write_text(host + "\n")
            result = self.run_script("vpn.sh")
            self.assertNotEqual(0, result.returncode)
            self.assertEqual("", result.stdout)
