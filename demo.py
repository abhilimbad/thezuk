"""A short BitTorrent transfer between three isolated loopback sessions."""
import os
import time
from pathlib import Path
from tempfile import TemporaryDirectory

from engine import Engine, lt

LOOPBACK = dict(listen_interfaces="127.0.0.1:0", outgoing_interfaces="127.0.0.1",
                enable_dht=False, enable_lsd=False, enable_upnp=False,
                enable_natpmp=False, allow_multiple_connections_per_ip=True)


class Demo:
    def __init__(self):
        self.temp = TemporaryDirectory()
        root = Path(self.temp.name)
        name = "thezuk-demo.bin"
        self.source = root / name
        self.source.write_bytes(os.urandom(12 * 1024 * 1024))
        files = lt.file_storage()
        files.add_file(name, self.source.stat().st_size)
        torrent = lt.create_torrent(files, 32768, lt.create_torrent.v1_only)
        lt.set_piece_hashes(torrent, self.temp.name)
        info = lt.torrent_info(torrent.generate())
        self.seeds = [lt.session(LOOPBACK) for _ in range(2)]
        for seed in self.seeds:
            config = seed.get_peer_class(lt.session.local_peer_class_id)
            config["upload_limit"] = 768 * 1024
            seed.set_peer_class(lt.session.local_peer_class_id, config)
            seed.add_torrent(dict(ti=info, save_path=self.temp.name))
        self.engine = Engine(root / "state", root, LOOPBACK)
        self.key = self.engine.add(lt.make_magnet_uri(info))
        self.handle = self.engine.handles[self.key]
        self.started = time.monotonic()
        self.connected = 0
        self.contributors = 0
        self.join()

    def join(self):
        if self.connected < 2:
            port = self.seeds[self.connected].listen_port()
            self.handle.connect_peer(("127.0.0.1", port))
            self.connected += 1

    def poll(self):
        self.engine.poll()
        state, s, _ = self.engine.status(self.key)
        if time.monotonic() - self.started >= 5:
            self.join()
        peers = self.handle.get_peer_info()
        self.contributors = max(self.contributors, sum(p.total_download > 0 for p in peers))
        return state, s

    def close(self):
        self.engine.close()
        for seed in self.seeds:
            seed.pause()
        self.seeds.clear()
        self.engine = self.handle = None
        self.temp.cleanup()
