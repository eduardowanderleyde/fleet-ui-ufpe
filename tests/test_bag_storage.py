import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "fleet_ws" / "scripts"))

from bag_storage import close_reader, storage_ids  # noqa: E402


class StorageIdsTests(unittest.TestCase):
    def _ids(self, metadata):
        with tempfile.TemporaryDirectory() as td:
            (Path(td) / "metadata.yaml").write_text(metadata, encoding="utf-8")
            return storage_ids(td)

    def test_metadata_do_bag_vem_primeiro(self):
        base = "rosbag2_bagfile_information:\n  storage_identifier: "
        self.assertEqual(self._ids(base + "sqlite3\n"), ["sqlite3", "mcap"])
        self.assertEqual(self._ids(base + "mcap\n"), ["mcap", "sqlite3"])

    def test_sem_metadata_ou_invalido_tenta_os_dois(self):
        self.assertEqual(storage_ids("/nao/existe"), ["mcap", "sqlite3"])
        for texto in ("", "lista\n", "a: [\n", "rosbag2_bagfile_information:\n"):
            self.assertEqual(self._ids(texto), ["mcap", "sqlite3"])


class CloseReaderTests(unittest.TestCase):
    def test_humble_sem_close_nao_quebra(self):
        close_reader(object())

    def test_jazzy_com_close_fecha(self):
        class Reader:
            closed = False

            def close(self):
                self.closed = True

        reader = Reader()
        close_reader(reader)
        self.assertTrue(reader.closed)


if __name__ == "__main__":
    unittest.main()
