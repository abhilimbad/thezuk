import os
import tempfile
import time
import unittest
from pathlib import Path

from engine import Engine, lt

LOCAL = dict(listen_interfaces="127.0.0.1:0", enable_dht=False,
             allow_multiple_connections_per_ip=True, enable_lsd=False, enable_upnp=False, enable_natpmp=False)


class Transfer(unittest.TestCase):
    def test_magnet(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            dest = root / "My Downloads"
            dest.mkdir()
            payload = os.urandom(4194304)
            (root / "sample.bin").write_bytes(payload)
            files = lt.file_storage()
            files.add_file("sample.bin", len(payload))
            torrent = lt.create_torrent(files, 32768, lt.create_torrent.v1_only)
            lt.set_piece_hashes(torrent, tmp)
            seeds = [lt.session(LOCAL) for _ in range(2)]
            info = lt.torrent_info(torrent.generate())
            for seed in seeds:
                cls = seed.get_peer_class(lt.session.local_peer_class_id)
                cls["upload_limit"] = 1024 * 1024
                seed.set_peer_class(lt.session.local_peer_class_id, cls)
                seed.add_torrent(dict(ti=info, save_path=tmp))
            link = lt.make_magnet_uri(info)
            engine = Engine(root / "state", dest, LOCAL)
            with self.assertRaises(ValueError):
                engine.add("wrong")
            key = engine.add(link)
            with self.assertRaises(ValueError):
                engine.add(link)
            engine.toggle(key)
            engine.close()
            del engine
            engine = Engine(root / "state", root, LOCAL)
            self.assertEqual(engine.folder, str(dest))
            self.assertEqual(engine.status(key)[0], "Paused")
            engine.toggle(key)
            handle = engine.handles[key]
            for seed in seeds:
                handle.connect_peer(("127.0.0.1", seed.listen_port()))
            contributors = 0
            for _ in range(300):
                engine.poll()
                contributors = max(contributors, sum(peer.total_download > 0 for peer in handle.get_peer_info()))
                if engine.status(key)[0] == "Completed":
                    break
                time.sleep(.05)
            self.assertEqual(engine.status(key)[0], "Completed")
            self.assertEqual(contributors, 2)
            target = Path(engine.jobs[key]["path"]) / "sample.bin"
            self.assertEqual(target.parent.parent, dest)
            engine.close()
            self.assertTrue((root / "state" / key).exists())
            engine.remove(key)
            self.assertEqual(target.read_bytes(), payload)
