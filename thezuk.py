import sys
import time
import html
import shutil
from pathlib import Path
from collections import deque

from PySide6.QtCore import Qt, QEvent, QTimer, QUrl, QStandardPaths, QPointF
from PySide6.QtGui import QIcon, QDesktopServices, QPainter, QColor, QPen, QPolygonF
from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QFrame, QHBoxLayout,
    QVBoxLayout, QLineEdit, QPushButton, QProgressBar, QScrollArea, QFileDialog,
    QMessageBox, QButtonGroup, QCheckBox, QDialog, QListWidget, QListWidgetItem)
from engine import Engine
from demo import Demo
from pieces import PieceMap

FOX = str(Path(__file__).with_name("fox.png"))
STYLE = """
QWidget {font-size:14px;color:#192344;background:transparent}
QCheckBox {color:#425378;spacing:7px}
QCheckBox::indicator {height:15px;width:15px;background:#fff;border:1px solid #96a7c6;border-radius:4px}
QCheckBox::indicator:checked {background:#2c59dd;border:3px solid #d6e3ff;width:11px;height:11px}
QCheckBox:checked {color:#174bcf;font-weight:600}
QListWidget {background:white; border:1px solid #dae3f1; border-radius:9px}
QListWidget::item {padding:7px}
QListWidget::item:selected {background:#dae6ff;color:#153c99}
QPushButton:disabled {color:#8492b4;background:#ebeff8}
QWidget#window {background:#f3f6fc}
QFrame#banner {background:qlineargradient(x1:0,y1:0,x2:1,y2:0,stop:0 #10193d,stop:1 #243c84)}
QFrame#card {background:white;border:1px solid #dde4f3;border-radius:16px}
QLineEdit {background:#f6f8fd;border:1px solid #dbe1ef;border-radius:9px;padding:12px;color:#14234b;selection-background-color:#2758dd}
QLineEdit:focus {border-color:#3465ef}
QPushButton {font-weight:600;border:0;border-radius:8px;padding:9px 13px;color:#44547a;background:#edf2fd}
QPushButton:hover {background:#dae5ff}
QPushButton:pressed {background:#ccdcff}
QPushButton#start {background:#2c59dd;color:white;padding:13px 20px}
QPushButton#start:hover {background:#2148bc}
QPushButton#tab {background:transparent;color:#63739a}
QPushButton#tab:hover {background:#e6ebf7}
QPushButton#tab:checked {background:#dce6ff;color:#1642bf}
QProgressBar {background:#eaf0fa;border-radius:4px}
QProgressBar::chunk {background:#3569ff;border-radius:4px}
QScrollArea {border:0}
"""

def size(n):
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1000 or unit == "TB":
            return f"{n:.1f} {unit}" if n and unit != "B" else f"{n:.0f} {unit}"
        n /= 1000


def label(text="", style=""):
    w = QLabel(text)
    w.setTextFormat(Qt.PlainText)
    w.setStyleSheet(style)
    return w


def button(text, action, name=""):
    b = QPushButton(text)
    b.setObjectName(name)
    b.clicked.connect(action)
    b.setCursor(Qt.PointingHandCursor)
    return b


def layout(parent=None, vertical=False, margin=0, gap=10):
    l = (QVBoxLayout if vertical else QHBoxLayout)(parent)
    l.setContentsMargins(margin, margin, margin, margin)
    l.setSpacing(gap)
    return l


class Graph(QWidget):
    def __init__(self):
        super().__init__()
        self.samples = deque([0]*80, maxlen=80)
        self.setFixedSize(166, 50)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        scale = 42 / max(1, max(self.samples))
        points = [QPointF(2+i*2, 46-x*scale) for i,x in enumerate(self.samples)]
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(95, 216, 255, 45))
        p.drawPolygon(QPolygonF(points + [QPointF(160,46), QPointF(2,46)]))
        p.setPen(QPen(QColor("#65e1ff"), 2))
        p.drawPolyline(QPolygonF(points))


class FilePicker(QDialog):
    def __init__(self, window, files, folder=None):
        super().__init__(window)
        self.setObjectName("window")
        self.setWindowTitle("Choose files")
        self.setWindowModality(Qt.WindowModal)
        self.resize(720, 470)
        try:
            self.free = shutil.disk_usage(folder).free if folder else None
        except OSError:
            self.free = None
        body = layout(self, True, 20, 12)
        body.addWidget(label("Choose files to download", "font-size:20px;font-weight:700"))
        tools = layout()
        search = QLineEdit()
        search.setPlaceholderText("Filter by filename")
        search.textChanged.connect(self.filter_files)
        tools.addWidget(search)
        tools.addWidget(button("All shown", lambda: self.mark(Qt.Checked)))
        tools.addWidget(button("None shown", lambda: self.mark(Qt.Unchecked)))
        body.addLayout(tools)
        self.list = QListWidget()
        self.list.setUniformItemSizes(True)
        self.list.setTextElideMode(Qt.ElideMiddle)
        body.addWidget(self.list, 1)
        self.entries = []
        for i, path, length in files:
            if not length:
                continue
            item = QListWidgetItem(f"{path}     ·     {size(length)}", self.list)
            item.setCheckState(Qt.Checked)
            self.entries.append((item, i, length))
        bottom = layout()
        self.total = label()
        bottom.addWidget(self.total, 1)
        bottom.addWidget(button("Later", self.reject))
        self.start = button("Download selected", self.accept, "start")
        bottom.addWidget(self.start)
        body.addLayout(bottom)
        self.space = label()
        body.addWidget(self.space)
        note = label("Shared pieces may include small parts of unchecked files.", "color:#53658b")
        body.addWidget(note)
        self.list.itemChanged.connect(self.update_total)
        self.update_total()

    def update_total(self):
        selected = {i: n for item, i, n in self.entries if item.checkState() == Qt.Checked}
        self.indexes = set(selected)
        self.total.setText(f"{len(selected)} of {len(self.entries)} selected   ·   {size(sum(selected.values()))}")
        fits = self.free is None or sum(selected.values()) <= self.free
        self.start.setEnabled(bool(self.indexes) and fits)
        self.space.setVisible(self.free is not None)
        if self.free is not None:
            self.space.setStyleSheet("color:#526389" if fits else "color:#a03c12;font-weight:600")
            self.space.setText(f"{size(self.free)} available" if fits else
                               f"Only {size(self.free)} available. Select fewer files or free up space.")

    def filter_files(self, text):
        for item, _, _ in self.entries:
            item.setHidden(text.casefold() not in item.text().casefold())

    def mark(self, state):
        self.list.blockSignals(True)
        for item, _, _ in self.entries:
            if not item.isHidden():
                item.setCheckState(state)
        self.list.blockSignals(False)
        self.update_total()


class Lab(QFrame):
    def __init__(self, window):
        super().__init__()
        self.setObjectName("card")
        self.demo = None
        self.rate = 0
        body = layout(self, True, 22, 11)
        title = layout()
        title.addWidget(label("Parallel download", "font-size:19px;font-weight:700"))
        title.addWidget(label("  LOCAL DEMO  ", "background:#dff5ef;color:#127362;font-size:11px;font-weight:700;padding:5px;border-radius:5px"))
        title.addStretch()
        self.add_peer = button("+ Second peer", self.join)
        title.addWidget(self.add_peer)
        title.addWidget(button("Close", self.stop))
        body.addLayout(title)
        self.message = label("", "color:#526389")
        self.message.setWordWrap(True)
        body.addWidget(self.message)
        self.map = PieceMap()
        body.addWidget(self.map, 1)
        self.stats = label("", "font-size:14px;color:#234eb5;font-weight:600")
        body.addWidget(self.stats)
        body.addWidget(label("Blue pieces are verified. Gold pieces are in progress. No public peers are used.", "color:#607099;font-size:13px"))
        self.hide()
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.window_ref = window

    def start(self):
        if self.demo:
            self.stop()
        try:
            self.demo = Demo()
        except (OSError, RuntimeError, ValueError) as exc:
            QMessageBox.warning(self, "Could not start the local transfer", str(exc))
            return
        self.show()
        self.timer.start(300)
        self.tick()
        self.window_ref.graph.samples = deque([0]*80, maxlen=80)
        self.window_ref.refresh()

    def join(self):
        self.demo.join()
        self.add_peer.hide()

    def tick(self):
        demo = self.demo
        state, s = demo.poll()
        self.add_peer.setVisible(demo.connected == 1)
        if state == "Error" or time.monotonic() - demo.started > 60:
            self.timer.stop()
            self.rate = 0
            self.message.setText("Local transfer interrupted. Close the demo and try again.")
            return
        count = self.map.display(s, demo.handle)
        if state == "Completed":
            self.timer.stop()
            self.message.setText(f"Complete. Verified all 12 MiB on this computer using {demo.contributors} local " + ("peers." if demo.contributors != 1 else "peer."))
        elif demo.connected == 1:
            self.message.setText("One local peer starts first. Add the second now or it will join after five seconds.")
        else:
            self.message.setText("Two peers on this computer are sharing a temporary file. Speeds are limited for the demo.")
        self.stats.setText(f"{count}     ·     {s.progress:.0%}     ·     {size(s.download_payload_rate)}/s")
        self.rate = s.download_payload_rate if state == "Active" else 0
        if state == "Completed":
            self.stats.setText(f"{count}     ·     100%     ·     Close to clear the temporary file")

    def stop(self):
        self.timer.stop()
        if self.demo:
            self.demo.close()
            self.demo = None
        self.hide()
        self.window_ref.graph.samples = deque([0]*80, maxlen=80)
        self.window_ref.refresh()


class Row(QFrame):
    def __init__(self, window, key):
        super().__init__()
        self.setObjectName("card")
        self.engine, self.key = window.engine, key
        self.job = self.engine.jobs[key]
        self.folder = self.job["path"]
        body = layout(self, True, 17)
        top = layout()
        self.title = label("", "font-size:16px;font-weight:700")
        self.title.setMinimumWidth(1)
        top.addWidget(self.title, 1)
        self.toggle = button("Pause", lambda: window.action(key))
        self.inspect = button("Piece map", window.refresh)
        self.inspect.setCheckable(True)
        top.addWidget(self.inspect)
        top.addWidget(self.toggle)
        top.addWidget(button("Show folder", lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(self.folder))))
        top.addWidget(button("Remove", lambda: window.remove(key)))
        body.addLayout(top)
        self.bar = QProgressBar()
        self.bar.setRange(0, 1000)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        body.addWidget(self.bar)
        self.info = label("", "color:#526389;font-size:13px")
        self.info.setWordWrap(True)
        body.addWidget(self.info)
        self.idle_since = None
        self.help = label("", "color:#895416;background:#fff6e4;padding:9px;border-radius:6px;font-size:13px")
        self.help.setWordWrap(True)
        body.addWidget(self.help)
        self.map = PieceMap()
        self.caption = label("", "font-size:13px;color:#53658b")
        body.addWidget(self.map)
        body.addWidget(self.caption)

    def show_status(self, state, s, detail):
        name = (s.name if s else self.job.get("name")) or Path(self.folder).name
        self.title.setToolTip(html.escape(name))
        self.title.setText(self.title.fontMetrics().elidedText(name, Qt.ElideMiddle, self.title.width()))
        self.toggle.setVisible(state != "Completed")
        self.toggle.setText({"Error":"Retry", "Paused":"Resume", "Ready":"Choose files…"}.get(state, "Pause"))
        available = bool(s and s.has_metadata and state in ("Paused", "Active"))
        self.inspect.setVisible(available)
        opened = available and self.inspect.isChecked()
        self.inspect.setText("Hide map" if opened else "Piece map")
        self.map.setVisible(opened)
        self.caption.setVisible(opened)
        if opened:
            count = self.map.display(s, self.engine.handles[self.key])
            self.caption.setText(f"{count}    ·    Blue is verified    ·    Gold is in progress")
        self.bar.setVisible(state != "Ready")
        self.bar.setValue(1000 if state == "Completed" else round(s.progress*1000) if s else 0)
        parts = [detail]
        if state == "Completed":
            parts.append(size(self.job["size"]))
        elif state == "Ready":
            parts.append(size(s.total))
        elif s and s.has_metadata:
            parts.extend([f"{s.progress:.1%}", f"{size(s.total_wanted_done)} of {size(s.total_wanted)}"])
        if state == "Active":
            parts.extend([f"{s.num_peers} peers ({s.num_seeds} seeds)", size(s.download_payload_rate)+"/s"])
            if s.download_payload_rate and s.has_metadata:
                mins = (s.total_wanted - s.total_wanted_done) // s.download_payload_rate // 60
                parts.append(f"~{mins} min left" if mins else "<1 min left")
        self.info.setText("    ·    ".join(parts))
        waiting = state == "Active" and detail in ("Finding peers", "Fetching metadata", "Waiting for pieces")
        self.idle_since = (self.idle_since or time.monotonic()) if waiting else None
        stalled = waiting and time.monotonic() - self.idle_since >= 25
        self.help.setVisible(stalled)
        if stalled:
            if not s.num_peers:
                message = "No peers connected yet. Check your connection or try a magnet with active seeders."
            elif not s.has_metadata:
                message = "Peers are connected but haven’t shared the file list yet. Discovery will continue."
            elif not s.num_seeds:
                message = "No complete seed is connected. Other peers may still provide the missing pieces."
            else:
                message = "A seed is connected. It may be busy serving other peers. Leave the transfer running."
            self.help.setText(message)


class Window(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.engine = engine
        self.setObjectName("window")
        self.setWindowTitle("thezuk")
        self.setAcceptDrops(True)
        self.setStyleSheet(STYLE)
        self.resize(960, 686)
        self.setMinimumSize(830, 640)
        outer = layout(self, True, gap=0)
        banner = QFrame(objectName="banner")
        top = layout(banner, gap=15)
        top.setContentsMargins(28, 20, 32, 20)
        logo = label()
        logo.setPixmap(QIcon(FOX).pixmap(78,78))
        top.addWidget(logo)
        top.addWidget(label("thezuk", "color:white;font-weight:800;font-size:34px;letter-spacing:-1px"))
        top.addStretch()
        self.graph = Graph()
        top.addWidget(self.graph)
        self.rates = []
        for text, color in (("↓  DOWNLOAD", "#74e6ff"), ("↑  UPLOAD", "#ffcf59")):
            col = layout(vertical=True, gap=4)
            col.addWidget(label(text, f"font-weight:700;color:{color};font-size:11px"))
            value = label("", "color:white;font-weight:600;font-size:18px")
            value.setMinimumWidth(110)
            self.rates.append(value)
            col.addWidget(value)
            top.addLayout(col)
        outer.addWidget(banner)
        main = layout(vertical=True, margin=24, gap=16)
        outer.addLayout(main, 1)
        panel = QFrame(objectName="card")
        form = layout(panel, True, 18, 12)
        line = layout()
        self.link = QLineEdit()
        self.link.setPlaceholderText("Paste or drop a magnet link")
        self.link.setAcceptDrops(False)
        self.link.returnPressed.connect(self.add)
        line.addWidget(self.link, 1)
        line.addWidget(button("Paste", self.paste))
        self.download = button("↓   Download", self.add, "start")
        line.addWidget(self.download)
        form.addLayout(line)
        folder = layout()
        folder.addWidget(label("Save to", "font-weight:600"))
        self.path = label("", "color:#54668b")
        self.path.setMinimumWidth(1)
        folder.addWidget(self.path, 1)
        folder.addWidget(button("Choose folder…", self.choose))
        self.select_files = QCheckBox("Choose files first")
        self.select_files.setToolTip("Fetch the file list before downloading any files.")
        self.select_files.toggled.connect(lambda checked: self.download.setText(
            "Get file list" if checked else "↓   Download"))
        folder.addWidget(self.select_files)
        form.addLayout(folder)
        main.addWidget(panel)
        self.warning = label("", "color:#ae460e")
        self.warning.setWordWrap(True)
        main.addWidget(self.warning)
        tabs = layout(gap=4)
        self.filters = QButtonGroup(self)
        self.tabs = {}
        for name in ("All", "Active", "Ready", "Paused", "Completed", "Error"):
            b = button(name, self.refresh, "tab")
            self.filters.addButton(b)
            b.setCheckable(True)
            self.tabs[name] = b
            tabs.addWidget(b)
        self.tabs["All"].setChecked(True)
        tabs.addStretch()
        main.addLayout(tabs)
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        stack = QWidget()
        self.rows = {}
        self.listing = layout(stack, True, gap=12)
        self.listing.addStretch()
        self.scroll.setWidget(stack)
        self.lab = Lab(self)
        main.addWidget(self.lab)
        main.addWidget(self.scroll, 1)
        self.empty = QFrame(objectName="card")
        center = layout(self.empty, True, gap=12)
        center.addStretch()
        symbol = label("⇣", "font-size:42px;color:#315fea;background:#e9efff;border-radius:30px")
        symbol.setFixedSize(60,60)
        symbol.setAlignment(Qt.AlignCenter)
        self.heading = label("", "font-size:19px;font-weight:700")
        self.hint = label("", "color:#617197")
        for w in (symbol, self.heading, self.hint):
            center.addWidget(w, 0, Qt.AlignCenter)
        self.try_demo = button("Try a local transfer", self.lab.start, "start")
        self.try_demo.setToolTip("Watch two local peers transfer a temporary 12 MiB file on this computer.")
        center.addWidget(self.try_demo, 0, Qt.AlignCenter)
        center.addStretch()
        main.addWidget(self.empty, 1)
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(750)
        self.backup = QTimer(self)
        self.backup.timeout.connect(engine.checkpoint)
        self.backup.start(30000)
        self.refresh()
        self.link.setFocus()

    def dragEnterEvent(self, event):
        if event.mimeData().text().strip().lower().startswith("magnet:?"):
            event.acceptProposedAction()

    def dropEvent(self, event):
        if self.offer(event.mimeData().text()):
            event.acceptProposedAction()

    def offer(self, text):
        link = text.strip()
        if not link.lower().startswith("magnet:?"):
            return False
        self.link.setText(link)
        self.link.setCursorPosition(0)
        self.link.setFocus()
        if self.isMinimized() or not self.isVisible():
            self.showNormal()
        self.raise_()
        self.activateWindow()
        return True

    def closeEvent(self, event):
        if self.lab.demo:
            self.lab.stop()
        super().closeEvent(event)

    def paste(self):
        self.link.setText(QApplication.clipboard().text().strip())
        self.link.setCursorPosition(0)
        self.link.setFocus()

    def choose(self):
        path = QFileDialog.getExistingDirectory(self, "Save new downloads to", self.engine.folder)
        if path:
            self.engine.folder = path
            self.engine.save()
            self.refresh()

    def add(self):
        try:
            self.engine.add(self.link.text(), choose=self.select_files.isChecked())
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Cannot start download", str(exc))
            return
        self.link.clear()
        if self.lab.demo:
            self.lab.stop()
        self.tabs["All"].setChecked(True)
        self.refresh()
        self.scroll.verticalScrollBar().setValue(0)

    def action(self, key):
        state = self.engine.status(key)[0]
        if state == "Completed":
            self.refresh()
            return
        if state == "Ready":
            picker = FilePicker(self, self.engine.files(key), self.engine.jobs[key]["path"])
            if picker.exec():
                self.engine.select(key, picker.indexes)
                self.tabs["All"].setChecked(True)
            picker.deleteLater()
        else:
            self.engine.toggle(key)
        self.refresh()

    def remove(self, key):
        if QMessageBox.question(self, "Remove transfer?", "Remove this transfer from the list? Downloaded files will stay on disk.") == QMessageBox.Yes:
            self.engine.remove(key)
            self.rows.pop(key).deleteLater()
            self.refresh()

    def refresh(self):
        e = self.engine
        e.poll()
        self.warning.setText(e.warning)
        self.warning.setVisible(bool(e.warning))
        self.path.setToolTip(html.escape(e.folder))
        self.path.setText(self.path.fontMetrics().elidedText(e.folder, Qt.ElideMiddle, self.path.width()))
        counts = dict.fromkeys(self.tabs, 0)
        down = up = shown = 0
        for key in e.jobs:
            if key not in self.rows:
                self.rows[key] = Row(self, key)
                self.listing.insertWidget(0, self.rows[key])
            row = self.rows[key]
            state, s, detail = e.status(key)
            counts[state] += 1
            counts["All"] += 1
            if s:
                down += s.download_payload_rate
                up += s.upload_payload_rate
            visible = self.tabs["All"].isChecked() or self.tabs[state].isChecked()
            row.setVisible(visible)
            if visible:
                shown += 1
                row.show_status(state, s, detail)
        for name, b in self.tabs.items():
            b.setText(f"{name}  {counts[name]}")
            b.setVisible(name not in ("Error", "Ready") or counts[name] > 0 or b.isChecked())
        if self.lab.demo:
            down = self.lab.rate
        self.graph.samples.append(down)
        self.graph.update()
        for w, rate in zip(self.rates, (down, up)):
            w.setText(size(rate)+"/s")
        self.try_demo.setVisible(not bool(e.jobs))
        self.empty.setVisible(not shown and not self.lab.demo)
        self.scroll.setVisible(bool(shown))
        self.heading.setText("No transfers here" if e.jobs else "Ready to download")
        self.hint.setText("Select All to see every transfer." if e.jobs else "Add a magnet link above or watch two local peers transfer a sample file.")


class MacApplication(QApplication):
    window = None
    pending = None

    def event(self, event):
        if event.type() == QEvent.FileOpen and event.url().scheme() == "magnet":
            link = bytes(event.url().toEncoded()).decode("ascii")
            if self.window is None:
                self.pending = link
                return True
            return self.window.offer(link)
        return super().event(event)


if __name__ == "__main__":
    app = MacApplication(sys.argv)
    app.setApplicationName("thezuk")
    app.setWindowIcon(QIcon(FOX))
    paths = QStandardPaths
    if "--smoke-test" in sys.argv:
        from tempfile import TemporaryDirectory
        scratch = TemporaryDirectory()
        engine = Engine(scratch.name, scratch.name, dict(
            listen_interfaces="127.0.0.1:0", enable_dht=False,
            enable_lsd=False, enable_upnp=False, enable_natpmp=False))
        if app.windowIcon().isNull() or not Path(FOX).is_file():
            sys.exit(2)
        QTimer.singleShot(1000, app.quit)
    else:
        engine = Engine(paths.writableLocation(paths.AppDataLocation),
                        paths.writableLocation(paths.DownloadLocation))
    app.aboutToQuit.connect(engine.close)
    window = Window(engine)
    app.window = window
    window.show()
    if app.pending:
        window.offer(app.pending)
    sys.exit(app.exec())
