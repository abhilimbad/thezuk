import os
import tempfile
import time
import unittest
from pathlib import Path

from engine import Engine, lt
from test_flow import LOCAL


def wait_until(condition):
    end = time.monotonic() + 18
    while not condition():
        if time.monotonic() >= end:
            raise AssertionError("Timed out waiting for local torrent")
        time.sleep(.05)


class Selection(unittest.TestCase):
    def test_one_file_and_restart(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bundle").mkdir()
            files = lt.file_storage()
            for f in ("a.bin", "b.bin"):
                data = os.urandom(1048576)
                (root / "bundle" / f).write_bytes(data)
                files.add_file("bundle/" + f, len(data))
            torrent = lt.create_torrent(files, 32768, lt.create_torrent.v1_only)
            lt.set_piece_hashes(torrent, tmp)
            info = lt.torrent_info(torrent.generate())
            seeds = [lt.session(LOCAL) for _ in range(2)]
            for seed in seeds:
                seed.add_torrent(dict(ti=info, save_path=tmp))
            e = Engine(root/"state", root, LOCAL)
            key = e.add(lt.make_magnet_uri(info), choose=True)
            path = Path(e.jobs[key]["path"]) / "bundle"
            h = e.handles[key]
            h.connect_peer(("127.0.0.1", seeds[0].listen_port()))
            wait_until(lambda: e.status(key)[0] == "Ready")
            self.assertEqual(h.status().total_payload_download, 0)
            self.assertEqual(h.get_file_priorities(), [0, 0])
            self.assertEqual(len(e.files(key)), 2)
            with self.assertRaises(ValueError):
                e.select(key, set())
            e.select(key, {1})
            wait_until(lambda: h.status().total_wanted == len(data))
            e.toggle(key)
            e.close()
            del h, e
            e = Engine(root/"state", root, LOCAL)
            h = e.handles[key]
            self.assertEqual(e.status(key)[0], "Paused")
            e.toggle(key)
            wait_until(lambda: h.status().total_wanted == len(data))
            self.assertEqual(h.get_file_priorities(), [0, 4])
            h.connect_peer(("127.0.0.1", seeds[1].listen_port()))
            wait_until(lambda: e.status(key)[0] == "Completed")
            e.close()
            self.assertEqual((path / "b.bin").read_bytes(), data)
            self.assertFalse((path / "a.bin").exists())
            e = Engine(root/"state", root, LOCAL)
            self.assertNotIn(key, e.handles)
            self.assertEqual(e.status(key)[0], "Completed")
            e.close()

    def test_bad_queue(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "queue.json"
            file.write_text("{")
            e = Engine(tmp, tmp, LOCAL)
            self.assertIn("Damaged", e.warning)
            self.assertEqual(next(Path(tmp).glob("queue-damaged-*")).read_text(), "{")
            e.close()
