import json
import re
import tempfile
import time
from pathlib import Path

import libtorrent as lt


def write(path, data):
    temp = path.with_suffix(".tmp")
    temp.write_bytes(data)
    temp.replace(path)


def parse(link):
    if not link.lower().startswith("magnet:?"):
        raise ValueError("Paste a magnet link beginning with magnet:?")
    try:
        params = lt.parse_magnet_uri(link)
    except RuntimeError as exc:
        raise ValueError("This magnet link has no valid torrent hash.") from exc
    return params


class Engine:
    def __init__(self, root, folder, settings=None):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.file = self.root / "queue.json"
        self.session = lt.session(settings or {"connections_limit": 400,
                                               "enable_dht": True,
                                               "enable_upnp": False,
                                               "enable_natpmp": False})
        self.handles = {}
        self.pending = set()
        self.errors = {}
        data = json.loads(self.file.read_text()) if self.file.exists() else {}
        self.folder = data.get("folder", str(folder))
        self.jobs = data.get("jobs", {})
        for key in self.jobs:
            self.start(key)

    def save(self):
        write(self.file, json.dumps(dict(folder=self.folder, jobs=self.jobs)).encode())

    def add(self, link):
        link = link.strip()
        p = parse(link)
        hashes = p.info_hashes
        key = str(hashes.v1 if hashes.has_v1() else hashes.v2)
        if key in self.jobs or self.session.find_torrent(hashes.get_best()).is_valid():
            raise ValueError("This torrent is already in your transfers.")
        prefix = re.sub(r'[^\w .-]', '_', p.name).strip('. ')[:40] or key[:10]
        path = tempfile.mkdtemp(prefix=prefix + "-", dir=self.folder)
        self.jobs[key] = dict(link=link, path=path, paused=False)
        self.start(key)
        self.save()
        return key

    def start(self, key):
        job = self.jobs[key]
        try:
            if not Path(job["path"]).is_dir():
                raise OSError("Folder unavailable. Reconnect the drive and retry.")
            try:
                p = lt.read_resume_data((self.root / key).read_bytes())
            except (OSError, RuntimeError):
                p = parse(job["link"])
            p.save_path = job["path"]
            p.flags &= ~(lt.torrent_flags.auto_managed | lt.torrent_flags.paused)
            p.flags |= lt.torrent_flags.duplicate_is_error
            if job["paused"]:
                p.flags |= lt.torrent_flags.paused
            self.handles[key] = self.session.add_torrent(p)
            self.errors.pop(key, None)
        except (RuntimeError, ValueError, OSError) as exc:
            self.errors[key] = str(exc)

    def toggle(self, key):
        if key in self.errors:
            self.start(key)
            return
        h = self.handles[key]
        paused = not self.jobs[key]["paused"] and not h.status().errc.value()
        if paused:
            h.pause()
        else:
            h.clear_error()
            h.resume()
        self.jobs[key]["paused"] = paused
        self.save()

    def remove(self, key):
        if key in self.handles:
            self.session.remove_torrent(self.handles.pop(key))
        self.pending.discard(key)
        self.errors.pop(key, None)
        del self.jobs[key]
        self.save()
        (self.root / key).unlink(missing_ok=True)

    def checkpoint(self):
        for key, h in self.handles.items():
            if key not in self.pending:
                h.save_resume_data(lt.save_resume_flags_t.save_info_dict)
                self.pending.add(key)

    def poll(self):
        for alert in self.session.pop_alerts():
            if isinstance(alert, (lt.save_resume_data_alert, lt.save_resume_data_failed_alert)):
                for key in list(self.pending):
                    if alert.handle == self.handles[key]:
                        self.pending.remove(key)
                        if isinstance(alert, lt.save_resume_data_alert):
                            write(self.root / key, lt.write_resume_data_buf(alert.params))
                        break

    def status(self, key):
        h = self.handles.get(key)
        if h is None:
            return "Error", None, self.errors[key]
        s = h.status()
        if s.errc.value():
            return "Error", s, s.errc.message()
        if s.is_seeding:
            if not s.paused:
                h.pause()
            return "Completed", s, "Verified"
        if self.jobs[key]["paused"]:
            return "Paused", s, "Paused"
        if not s.has_metadata:
            detail = "Finding peers" if not s.num_peers else "Fetching metadata"
        elif s.state in (lt.torrent_status.checking_files, lt.torrent_status.checking_resume_data):
            detail = "Checking files"
        else:
            detail = "Downloading" if s.download_payload_rate else "Waiting for peers"
        return "Active", s, detail

    def close(self):
        self.session.pause()
        self.checkpoint()
        end = time.monotonic() + 3
        while self.pending and time.monotonic() < end:
            self.session.wait_for_alert(100)
            self.poll()
