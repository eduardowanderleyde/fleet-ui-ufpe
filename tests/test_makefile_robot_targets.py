"""Testes para P09: alvos antigos robot-* em Jazzy devem avisar e apontar *-humble."""

import shutil
import subprocess
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("make"), "make não está instalado")
class MakefileRobotTargetsTests(unittest.TestCase):
    def _run_make(self, target: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            ["make", "-C", str(REPO_ROOT), "COMPOSE=false", target],
            capture_output=True,
            text=True,
            check=False,
        )

    def test_old_robot_targets_fail_with_humble_hint(self):
        cases = [
            ("robot-check", "robot-check-humble"),
            ("robot-up", "robot-up-humble"),
            ("robot-up-terminal", "robot-up-humble-terminal"),
        ]
        for old_target, humble_target in cases:
            with self.subTest(target=old_target):
                res = self._run_make(old_target)
                self.assertNotEqual(res.returncode, 0)
                output = res.stdout + res.stderr
                self.assertIn(humble_target, output)
                self.assertIn("ROBOT_NAMESPACE=tb1", output)
                self.assertIn("make robot-build-humble", output)
                self.assertIn("ALLOW_JAZZY_ROBOT=1", output)

    def test_allow_jazzy_robot_dry_run_reaches_compose(self):
        res = subprocess.run(
            [
                "make",
                "-n",
                "-C",
                str(REPO_ROOT),
                "ALLOW_JAZZY_ROBOT=1",
                "robot-up",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("docker-compose.robot.yml", res.stdout)

    def test_cin_shortcuts_inject_tb1_and_robot_ip(self):
        for shortcut, underlying in (
            ("cin-diag", "robot-dds-diag-humble"),
            ("cin-check", "robot-check-humble"),
            ("cin-up", "robot-up-humble"),
            ("cin-up-terminal", "robot-up-humble-terminal"),
        ):
            with self.subTest(target=shortcut):
                res = subprocess.run(
                    ["make", "-n", "-C", str(REPO_ROOT), shortcut],
                    capture_output=True,
                    text=True,
                    check=False,
                )
                self.assertEqual(res.returncode, 0, msg=res.stderr)
                self.assertIn(underlying, res.stdout)
                self.assertIn("ROBOT_NAMESPACE=tb1", res.stdout)
                self.assertIn("ROBOT_IP=192.168.50.11", res.stdout)

    def test_robot_up_humble_sets_ros_distro_humble_last_and_creates_host_dirs(self):
        res = subprocess.run(
            ["make", "-n", "-C", str(REPO_ROOT), "robot-up-humble"],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("fleet_ws/collections", res.stdout)
        self.assertIn("fleet_ws/agent_runs", res.stdout)
        self.assertIn("/tmp/fleet_dds", res.stdout)
        self.assertGreater(res.stdout.rfind("ROS_DISTRO=humble"), res.stdout.rfind("ROS_DISTRO=jazzy"))

    def test_dds_diag_does_not_abort_if_ip_command_missing(self):
        res = subprocess.run(
            [
                "make",
                "-n",
                "-C",
                str(REPO_ROOT),
                "robot-dds-diag-humble",
                "ROBOT_IP=192.168.50.11",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("ip -4 addr 2>/dev/null ||", res.stdout)
        self.assertIn('ip route get "192.168.50.11" 2>/dev/null ||', res.stdout)


if __name__ == "__main__":
    unittest.main()
