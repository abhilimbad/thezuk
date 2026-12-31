import json
import re
import tempfile
from uuid import uuid4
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


def identity(params):
    hashes = params.info_hashes
    return str(hashes.v1 if hashes.has_v1() else hashes.v2)


def valid_job(key, job):
    # Queue keys double as local resume filenames. Only accept torrent hashes.
    return (isinstance(key, str) and re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", key)
            and isinstance(job, dict) and isinstance(job.get("link"), str)
            and isinstance(job.get("path"), str) and Path(job["path"]).is_absolute()
            and isinstance(job.get("paused"), bool)
            and isinstance(job.get("choose", False), bool)
            and isinstance(job.get("completed", False), bool)
            and (not job.get("completed") or (isinstance(job.get("size"), int)
                 and isinstance(job.get("name"), str)))
            and isinstance(job.get("priorities", []), list)
            and all(x in (0, 4) for x in job.get("priorities", [])))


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
        self.warning = ""
        try:
            data = json.loads(self.file.read_text()) if self.file.exists() else {}
            if not isinstance(data, dict) or not isinstance(data.get("jobs", {}), dict):
                raise ValueError
            if not isinstance(data.get("folder", ""), str):
                raise ValueError
            if not all(valid_job(k, j) for k, j in data.get("jobs", {}).items()):
                raise ValueError
        except ValueError:
            backup = self.root / f"queue-damaged-{uuid4().hex}.json"
            self.file.rename(backup)
            self.warning = f"Damaged queue saved to {backup}. Your downloads are still on disk."
            data = {}
        self.folder = data.get("folder", str(folder))
        self.jobs = data.get("jobs", {})
        for key in self.jobs:
            self.start(key)

    def save(self):
        try:
            write(self.file, json.dumps(dict(folder=self.folder, jobs=self.jobs)).encode())
        except OSError as exc:
            self.warning = f"Could not save your transfers. {exc}"

    def add(self, link, choose=False):
        link = link.strip()
        p = parse(link)
        hashes = p.info_hashes
        key = identity(p)
        if key in self.jobs or self.session.find_torrent(hashes.get_best()).is_valid():
            raise ValueError("This torrent is already in your transfers.")
        prefix = re.sub(r'[^\w .-]', '_', p.name).strip('. ')[:40] or key[:10]
        path = tempfile.mkdtemp(prefix=prefix + "-", dir=self.folder)
        self.jobs[key] = dict(link=link, path=path, paused=False, choose=choose)
        self.start(key)
        self.save()
        return key

    def start(self, key):
        job = self.jobs[key]
        try:
            if not Path(job["path"]).is_dir():
                raise OSError("Folder unavailable. Reconnect the drive and retry.")
            if job.get("completed"):
                self.errors.pop(key, None)
                return
            magnet = parse(job["link"])
            if identity(magnet) != key:
                raise ValueError("Stored link does not match the transfer.")
            try:
                p = lt.read_resume_data((self.root / key).read_bytes())
                if key not in (str(p.info_hashes.v1), str(p.info_hashes.v2)):
                    p = magnet
            except (OSError, RuntimeError, ValueError):
                p = magnet
            p.save_path = job["path"]
            p.flags &= ~(lt.torrent_flags.auto_managed | lt.torrent_flags.paused)
            p.flags |= lt.torrent_flags.duplicate_is_error
            if job.get("choose"):
                p.flags |= lt.torrent_flags.default_dont_download
                p.file_priorities = []
            elif "priorities" in job:
                p.flags &= ~lt.torrent_flags.default_dont_download
                p.file_priorities = job["priorities"]
            if job["paused"]:
                p.flags |= lt.torrent_flags.paused
            self.handles[key] = self.session.add_torrent(p)
            self.errors.pop(key, None)
        except (RuntimeError, ValueError, OSError) as exc:
            self.errors[key] = str(exc)

    def files(self, key):
        storage = self.handles[key].torrent_file().files()
        return [(i, storage.file_path(i), storage.file_size(i))
                for i in range(storage.num_files())
                if not storage.file_flags(i) & lt.file_storage.flag_pad_file]

    def select(self, key, indexes):
        job = self.jobs[key]
        h = self.handles[key]
        if not job.get("choose") or not h.status().has_metadata:
            raise ValueError("File selection is unavailable.")
        priorities = [0] * h.torrent_file().num_files()
        for i, _, length in self.files(key):
            if i in indexes and length:
                priorities[i] = 4
        if not any(priorities):
            raise ValueError("Select at least one non-empty file.")
        h.unset_flags(lt.torrent_flags.default_dont_download)
        h.prioritize_files(priorities)
        job.update(choose=False, priorities=priorities, paused=False)
        h.resume()
        h.force_reannounce()
        self.save()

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
        try:
            (self.root / key).unlink(missing_ok=True)
        except OSError as exc:
            self.warning = f"Could not remove the resume file. {exc}"

    def checkpoint(self):
        for key, h in self.handles.items():
            if key not in self.pending and (not self.jobs[key].get("completed") or not (self.root / key).exists()):
                h.save_resume_data(lt.save_resume_flags_t.save_info_dict)
                self.pending.add(key)

    def poll(self):
        for alert in self.session.pop_alerts():
            if isinstance(alert, (lt.save_resume_data_alert, lt.save_resume_data_failed_alert)):
                for key in list(self.pending):
                    if alert.handle == self.handles[key]:
                        self.pending.remove(key)
                        if isinstance(alert, lt.save_resume_data_alert):
                            try:
                                write(self.root / key, lt.write_resume_data_buf(alert.params))
                            except OSError as exc:
                                self.warning = f"Could not save resume data. {exc}"
                        break

    def status(self, key):
        job = self.jobs[key]
        h = self.handles.get(key)
        if key in self.errors:
            return "Error", None, self.errors[key]
        if job.get("completed"):
            return "Completed", None, "Verified"
        s = h.status()
        if s.errc.value():
            return "Error", s, s.errc.message()
        if job.get("choose") and s.has_metadata:
            if not s.paused:
                h.pause()
            return "Ready", s, "Choose files to start"
        if s.is_seeding or (s.is_finished and s.total_wanted > 0 and
                            s.total_wanted_done == s.total_wanted):
            if not s.paused:
                h.pause()
            job.update(completed=True, name=s.name, size=s.total_wanted)
            self.save()
            return "Completed", s, "Verified"
        if job["paused"]:
            return "Paused", s, "Paused"
        if not s.has_metadata:
            detail = "Finding peers" if not s.num_peers else "Fetching metadata"
        elif s.state in (lt.torrent_status.checking_files, lt.torrent_status.checking_resume_data):
            detail = "Checking files"
        else:
            if s.download_payload_rate:
                detail = "Downloading"
            elif s.num_peers:
                detail = "Waiting for pieces"
            else:
                detail = "Finding peers"
        return "Active", s, detail

    def close(self):
        self.session.pause()
        self.checkpoint()
        end = time.monotonic() + 3
        while self.pending and time.monotonic() < end:
            self.session.wait_for_alert(100)
            self.poll()
