"""Descoberta do DDS por unicast com o TurtleBot4 real (diagnóstico de 19/11/2026)."""
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "fleet_ws" / "scripts"))

import cyclone_unicast as cu  # noqa: E402


def _robot_link():
    # robot_link não depende do main.py (que puxa SDKs que nem todo PC tem).
    sys.path.insert(0, str(ROOT / "backend"))
    import robot_link
    return robot_link


class BuildXmlTests(unittest.TestCase):
    def test_same_shape_as_the_config_that_worked_on_19_11(self):
        root = ET.fromstring(cu.build_xml("192.168.50.11", "192.168.50.102"))
        domain = root.find("Domain")
        self.assertEqual(domain.find("General/Interfaces/NetworkInterface").get("address"),
                         "192.168.50.102")
        self.assertEqual(domain.find("Discovery/Peers/Peer").get("address"), "192.168.50.11")
        self.assertEqual(domain.find("Discovery/ParticipantIndex").text, "auto")
        self.assertEqual(domain.find("Discovery/MaxAutoParticipantIndex").text, "100")
        # Multicast continua no padrão do Cyclone (não força AllowMulticast).
        self.assertIsNone(domain.find("General/AllowMulticast"))
        # Manual TB4/Create3: DontRoute true (locators usb0).
        self.assertEqual(domain.find("General/DontRoute").text, "true")
        # Anti-fragmentação Wi-Fi (campo 1/12/2026): Cyclone 0.10 / Humble.
        self.assertEqual(domain.find("General/MaxMessageSize").text, "1400B")
        self.assertEqual(domain.find("General/FragmentSize").text, "1300B")
        self.assertIsNone(domain.find("Tracing"))

    def test_extra_peers_and_pc_override(self):
        root = ET.fromstring(cu.build_xml(
            "192.168.50.11", "192.168.50.102",
            extra_peers=["192.168.50.20", "192.168.50.11"],
        ))
        peers = [p.get("address") for p in root.findall("Domain/Discovery/Peers/Peer")]
        self.assertEqual(peers, ["192.168.50.11", "192.168.50.20"])

    def test_disable_multicast_opt_in(self):
        root = ET.fromstring(cu.build_xml("192.168.50.11", "192.168.50.102",
                                          disable_multicast=True))
        self.assertEqual(root.find("Domain/General/AllowMulticast").text, "false")

    def test_small_msg_opt_out(self):
        root = ET.fromstring(cu.build_xml("192.168.50.11", "192.168.50.102", small_msg=False))
        self.assertIsNone(root.find("Domain/General/MaxMessageSize"))
        self.assertIsNone(root.find("Domain/General/FragmentSize"))
        self.assertEqual(root.find("Domain/General/DontRoute").text, "true")
        self.assertEqual(root.find("Domain/General/Interfaces/NetworkInterface").get("address"),
                         "192.168.50.102")

    def test_dont_route_opt_out(self):
        root = ET.fromstring(cu.build_xml("192.168.50.11", "192.168.50.103", dont_route=False))
        self.assertIsNone(root.find("Domain/General/DontRoute"))
        self.assertEqual(root.find("Domain/General/MaxMessageSize").text, "1400B")

    def test_trace_opt_in(self):
        root = ET.fromstring(cu.build_xml("192.168.50.11", "192.168.50.103", trace=True))
        self.assertEqual(root.find("Domain/Tracing/Verbosity").text, "fine")
        self.assertEqual(root.find("Domain/Tracing/OutputFile").text, "/tmp/fleet_dds/cdds.log")

    def test_custom_max_msg_shrinks_fragment(self):
        root = ET.fromstring(cu.build_xml(
            "192.168.50.11", "192.168.50.103", max_msg="1200B"))
        self.assertEqual(root.find("Domain/General/MaxMessageSize").text, "1200B")
        self.assertEqual(root.find("Domain/General/FragmentSize").text, "1100B")

    def test_normalize_size(self):
        self.assertEqual(cu.normalize_size("1400"), "1400B")
        self.assertEqual(cu.normalize_size("1400 B"), "1400B")
        self.assertEqual(cu.normalize_size("2kB"), "2KB")
        with self.assertRaises(ValueError):
            cu.normalize_size("grande")

    def test_small_msg_env_helpers(self):
        self.assertTrue(cu.small_msg_enabled({}))
        self.assertFalse(cu.small_msg_enabled({"ROBOT_DDS_SMALL_MSG": "false"}))
        self.assertEqual(cu.max_message_size({"ROBOT_DDS_MAX_MSG": "1200"}), "1200B")
        self.assertTrue(cu.dont_route_enabled({}))
        self.assertFalse(cu.dont_route_enabled({"ROBOT_DDS_DONTROUTE": "false"}))
        self.assertFalse(cu.trace_enabled({}))
        self.assertTrue(cu.trace_enabled({"ROBOT_DDS_TRACE": "1"}))

    def test_without_local_ip_still_has_small_msg_and_dont_route(self):
        root = ET.fromstring(cu.build_xml("192.168.50.11", None))
        self.assertIsNone(root.find("Domain/General/Interfaces"))
        self.assertEqual(root.find("Domain/General/DontRoute").text, "true")
        self.assertEqual(root.find("Domain/General/MaxMessageSize").text, "1400B")
        self.assertEqual(root.find("Domain/Discovery/Peers/Peer").get("address"), "192.168.50.11")

    def test_without_local_ip_and_all_opts_off_omits_general(self):
        root = ET.fromstring(cu.build_xml(
            "192.168.50.11", None, small_msg=False, dont_route=False))
        self.assertIsNone(root.find("Domain/General"))
        self.assertEqual(root.find("Domain/Discovery/Peers/Peer").get("address"), "192.168.50.11")

    def test_invalid_ip_is_rejected(self):
        with self.assertRaises(ValueError):
            cu.build_xml("192.168.50", None)
        self.assertEqual(cu.main(["nao-e-ip"]), 2)

    def test_local_ip_for_loopback_is_none(self):
        self.assertIsNone(cu.local_ip_for("127.0.0.1"))

    def test_pc_ip_overrides_route_detection(self):
        with patch.object(cu, "local_ip_from_route", return_value="192.168.50.200"), \
             patch.object(cu, "local_ip_from_socket", return_value="192.168.50.200"):
            self.assertEqual(cu.local_ip_for("192.168.50.11", pc_ip="192.168.50.102"),
                             "192.168.50.102")

    def test_route_get_preferred_over_socket(self):
        with patch.object(cu, "local_ip_from_route", return_value="192.168.50.102") as route, \
             patch.object(cu, "local_ip_from_socket", return_value="10.0.0.1") as sock:
            self.assertEqual(cu.local_ip_for("192.168.50.11"), "192.168.50.102")
            route.assert_called_once()
            sock.assert_not_called()

    def test_socket_fallback_when_route_fails(self):
        with patch.object(cu, "local_ip_from_route", return_value=None), \
             patch.object(cu, "local_ip_from_socket", return_value="192.168.50.102"):
            self.assertEqual(cu.local_ip_for("192.168.50.11"), "192.168.50.102")

    def test_parse_route_get_src(self):
        fake = "192.168.50.11 dev wlan0 src 192.168.50.102 uid 1000\n"
        with patch("subprocess.check_output", return_value=fake):
            self.assertEqual(cu.local_ip_from_route("192.168.50.11"), "192.168.50.102")

    def test_parse_peers(self):
        self.assertEqual(cu.parse_peers("192.168.50.20, 192.168.50.21"),
                         ["192.168.50.20", "192.168.50.21"])
        self.assertEqual(cu.parse_peers(""), [])

    def test_unicast_enabled_opt_out(self):
        self.assertTrue(cu.unicast_enabled({}))
        self.assertFalse(cu.unicast_enabled({"ROBOT_UNICAST": "false"}))
        self.assertFalse(cu.unicast_enabled({"ROBOT_DDS_UNICAST": "0"}))
        self.assertTrue(cu.unicast_enabled({"ROBOT_UNICAST": "true"}))

    def test_cli_writes_the_file_and_prints_its_path(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "c.xml")
            r = subprocess.run([sys.executable, str(ROOT / "fleet_ws/scripts/cyclone_unicast.py"),
                                "192.168.50.11", "--out", out], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.strip(), out)
            self.assertIn('Peer address="192.168.50.11"', Path(out).read_text())

    def test_write_from_env_respects_opt_out(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "c.xml")
            self.assertIsNone(cu.write_from_env(
                {"ROBOT_IP": "192.168.50.11", "ROBOT_UNICAST": "false"}, out=out))
            self.assertFalse(Path(out).exists())

    def test_describe_uri(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "c.xml")
            Path(path).write_text(cu.build_xml("192.168.50.11", "192.168.50.102",
                                               ["192.168.50.20"], trace=True), encoding="utf-8")
            info = cu.describe_uri(f"file://{path}")
            self.assertEqual(info["interface"], "192.168.50.102")
            self.assertEqual(info["peers"], ["192.168.50.11", "192.168.50.20"])
            self.assertEqual(info["max_message_size"], "1400B")
            self.assertEqual(info["fragment_size"], "1300B")
            self.assertTrue(info["dont_route"])
            self.assertEqual(info["trace_file"], "/tmp/fleet_dds/cdds.log")

    def test_write_from_env_respects_small_msg_and_max_msg(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "c.xml")
            cu.write_from_env({
                "ROBOT_IP": "192.168.50.11",
                "PC_IP": "192.168.50.103",
                "ROBOT_DDS_MAX_MSG": "1400B",
            }, out=out)
            text = Path(out).read_text()
            self.assertIn("<MaxMessageSize>1400B</MaxMessageSize>", text)
            self.assertIn("<FragmentSize>1300B</FragmentSize>", text)
            self.assertIn("<DontRoute>true</DontRoute>", text)
            self.assertIn('NetworkInterface address="192.168.50.103"', text)
            self.assertNotIn("<Tracing>", text)

            out2 = os.path.join(d, "c2.xml")
            cu.write_from_env({
                "ROBOT_IP": "192.168.50.11",
                "PC_IP": "192.168.50.103",
                "ROBOT_DDS_SMALL_MSG": "false",
                "ROBOT_DDS_DONTROUTE": "false",
                "ROBOT_DDS_TRACE": "1",
            }, out=out2)
            text2 = Path(out2).read_text()
            self.assertNotIn("MaxMessageSize", text2)
            self.assertNotIn("DontRoute", text2)
            self.assertIn("<Verbosity>fine</Verbosity>", text2)
            self.assertIn("/tmp/fleet_dds/cdds.log", text2)
            self.assertIn('NetworkInterface address="192.168.50.103"', text2)

    def test_allow_multicast_spdp_from_env_and_describe(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "spdp.xml")
            cu.write_from_env({
                "ROBOT_IP": "192.168.50.11",
                "PC_IP": "192.168.50.102",
                "ROBOT_PEERS": "192.168.50.100",
                "ROBOT_DDS_ALLOW_MULTICAST": "spdp",
            }, out=out)
            text = Path(out).read_text()
            self.assertIn("<AllowMulticast>spdp</AllowMulticast>", text)
            self.assertIn('<Peer address="192.168.50.100"/>', text)
            info = cu.describe_uri(f"file://{out}")
            self.assertEqual(info["allow_multicast"], "spdp")
            self.assertEqual(info["peers"], ["192.168.50.11", "192.168.50.100"])


class EntrypointTests(unittest.TestCase):
    """O entrypoint gera o XML só quando deve (sem ROS: o source é trocado por um stub)."""

    def run_entrypoint(self, env):
        with tempfile.TemporaryDirectory() as d:
            ros = Path(d, "opt/ros/humble")
            ros.mkdir(parents=True)
            (ros / "setup.bash").write_text("")
            script = (ROOT / "docker/entrypoint.sh").read_text().replace(
                '"/opt/ros/', f'"{d}/opt/ros/')
            ep = Path(d, "entrypoint.sh")
            ep.write_text(script)
            full = {"PATH": os.environ["PATH"], "ROS_DISTRO": "humble",
                    "FLEET_ROOT": str(ROOT), **env}
            r = subprocess.run(["bash", str(ep), "bash", "-c", 'echo "URI=${CYCLONEDDS_URI:-}"'],
                               capture_output=True, text=True, env=full)
            self.assertEqual(r.returncode, 0, r.stderr)
            return r.stdout.strip().split("URI=", 1)[1]

    def test_generates_with_robot_ip_and_cyclone(self):
        uri = self.run_entrypoint({"ROBOT_IP": "192.168.50.11",
                                   "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp"})
        self.assertEqual(uri, "file://" + cu.DEFAULT_OUT)

    def test_keeps_a_hand_made_uri(self):
        uri = self.run_entrypoint({"ROBOT_IP": "192.168.50.11", "CYCLONEDDS_URI": "file:///meu.xml",
                                   "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp"})
        self.assertEqual(uri, "file:///meu.xml")

    def test_off_without_robot_ip_or_when_disabled_or_with_fastdds(self):
        self.assertEqual(self.run_entrypoint({"RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp"}), "")
        self.assertEqual(self.run_entrypoint({"ROBOT_IP": "192.168.50.11", "ROBOT_UNICAST": "false",
                                              "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp"}), "")
        self.assertEqual(self.run_entrypoint({"ROBOT_IP": "192.168.50.11", "ROBOT_DDS_UNICAST": "false",
                                              "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp"}), "")
        self.assertEqual(self.run_entrypoint({"ROBOT_IP": "192.168.50.11",
                                              "RMW_IMPLEMENTATION": "rmw_fastrtps_cpp"}), "")

    def test_pc_ip_and_peers_reach_the_xml(self):
        uri = self.run_entrypoint({
            "ROBOT_IP": "192.168.50.11",
            "PC_IP": "192.168.50.102",
            "ROBOT_PEERS": "192.168.50.20",
            "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp",
        })
        path = uri.removeprefix("file://")
        text = Path(path).read_text()
        self.assertIn('NetworkInterface address="192.168.50.102"', text)
        self.assertIn('Peer address="192.168.50.20"', text)
        self.assertIn("<MaxMessageSize>1400B</MaxMessageSize>", text)
        self.assertIn("<FragmentSize>1300B</FragmentSize>", text)
        self.assertIn("<DontRoute>true</DontRoute>", text)

    def test_max_msg_env_reaches_the_xml(self):
        uri = self.run_entrypoint({
            "ROBOT_IP": "192.168.50.11",
            "PC_IP": "192.168.50.103",
            "ROBOT_DDS_MAX_MSG": "1400B",
            "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp",
        })
        text = Path(uri.removeprefix("file://")).read_text()
        self.assertIn("<MaxMessageSize>1400B</MaxMessageSize>", text)
        self.assertIn("<DontRoute>true</DontRoute>", text)
        self.assertIn('NetworkInterface address="192.168.50.103"', text)

    def test_dontroute_and_trace_env_reach_the_xml(self):
        uri = self.run_entrypoint({
            "ROBOT_IP": "192.168.50.11",
            "PC_IP": "192.168.50.103",
            "ROBOT_DDS_DONTROUTE": "false",
            "ROBOT_DDS_TRACE": "1",
            "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp",
        })
        text = Path(uri.removeprefix("file://")).read_text()
        self.assertNotIn("DontRoute", text)
        self.assertIn("<Verbosity>fine</Verbosity>", text)
        self.assertIn("/tmp/fleet_dds/cdds.log", text)


class RobotLinkDdsEnvTests(unittest.TestCase):
    def setUp(self):
        self.rl = _robot_link()
        self.ws = str(ROOT / "fleet_ws")

    def test_ip_from_the_screen_gets_its_own_xml(self):
        env = {"RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp",
               "CYCLONEDDS_URI": "file://" + cu.DEFAULT_OUT}
        with patch.object(cu, "local_ip_for", return_value="192.168.50.102"):
            extra = self.rl.dds_env("192.168.50.12", env, self.ws)
        path = extra["CYCLONEDDS_URI"].removeprefix("file://")
        self.assertIn('Peer address="192.168.50.12"', Path(path).read_text())

    def test_respects_off_switch_hand_made_uri_and_fastdds(self):
        self.assertEqual(self.rl.dds_env("192.168.50.11", {"RMW_IMPLEMENTATION": "rmw_fastrtps_cpp"},
                                         self.ws), {})
        self.assertEqual(self.rl.dds_env("192.168.50.11", {"RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp",
                                                           "ROBOT_UNICAST": "false"}, self.ws), {})
        self.assertEqual(self.rl.dds_env("192.168.50.11", {"RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp",
                                                           "ROBOT_DDS_UNICAST": "false"}, self.ws), {})
        self.assertEqual(self.rl.dds_env("192.168.50.11", {"RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp",
                                                           "CYCLONEDDS_URI": "file:///meu.xml"},
                                         self.ws), {})

    def test_passes_pc_ip_and_extra_peers(self):
        env = {
            "RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp",
            "PC_IP": "192.168.50.102",
            "ROBOT_PEERS": "192.168.50.20",
        }
        extra = self.rl.dds_env("192.168.50.11", env, self.ws)
        path = extra["CYCLONEDDS_URI"].removeprefix("file://")
        text = Path(path).read_text()
        self.assertIn('NetworkInterface address="192.168.50.102"', text)
        self.assertIn('Peer address="192.168.50.20"', text)


if __name__ == "__main__":
    unittest.main()
