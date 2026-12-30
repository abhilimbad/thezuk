import sys
from pathlib import Path
from collections import deque

from PySide6.QtCore import Qt, QTimer, QUrl, QStandardPaths, QPointF
from PySide6.QtGui import QIcon, QDesktopServices, QPainter, QColor, QPen, QPolygonF
from PySide6.QtWidgets import (QApplication, QWidget, QLabel, QFrame, QHBoxLayout,
    QVBoxLayout, QLineEdit, QPushButton, QProgressBar, QScrollArea, QFileDialog,
    QMessageBox, QButtonGroup)
from engine import Engine

FOX = str(Path(__file__).with_name("fox.png"))
STYLE = """
QWidget {font-size:14px;color:#192344;background:transparent}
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


class Row(QFrame):
    def __init__(self, window, key):
        super().__init__()
        self.setObjectName("card")
        self.folder = window.engine.jobs[key]["path"]
        body = layout(self, True, 17)
        top = layout()
        self.title = label("", "font-size:16px;font-weight:700")
        self.title.setMinimumWidth(1)
        top.addWidget(self.title, 1)
        self.toggle = button("Pause", lambda: window.action(key))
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

    def show_status(self, state, s, detail):
        name = (s.name if s else "") or Path(self.folder).name
        self.title.setToolTip(name)
        self.title.setText(self.title.fontMetrics().elidedText(name, Qt.ElideMiddle, self.title.width()))
        self.toggle.setVisible(state != "Completed")
        self.toggle.setText({"Error":"Retry", "Paused":"Resume"}.get(state, "Pause"))
        self.bar.setValue(round(s.progress*1000) if s else 0)
        parts = [detail]
        if s and s.has_metadata:
            parts.extend([f"{s.progress:.1%}", f"{size(s.total_wanted_done)} of {size(s.total_wanted)}"])
        if state == "Active":
            parts.extend([f"{s.num_peers} peers", size(s.download_payload_rate)+"/s"])
            if s.download_payload_rate and s.has_metadata:
                mins = (s.total_wanted - s.total_wanted_done) // s.download_payload_rate // 60
                parts.append(f"~{mins} min left" if mins else "<1 min left")
        self.info.setText("    ·    ".join(parts))


class Window(QWidget):
    def __init__(self, engine):
        super().__init__()
        self.engine = engine
        self.setObjectName("window")
        self.setWindowTitle("thezuk")
        self.setStyleSheet(STYLE)
        self.resize(900, 630)
        self.setMinimumSize(760, 510)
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
        self.link.setPlaceholderText("Paste a magnet link here")
        self.link.returnPressed.connect(self.add)
        line.addWidget(self.link, 1)
        line.addWidget(button("Paste", self.paste))
        line.addWidget(button("↓   Download", self.add, "start"))
        form.addLayout(line)
        folder = layout()
        folder.addWidget(label("Save to", "font-weight:600"))
        self.path = label("", "color:#54668b")
        self.path.setMinimumWidth(1)
        folder.addWidget(self.path, 1)
        folder.addWidget(button("Choose folder…", self.choose))
        form.addLayout(folder)
        main.addWidget(panel)
        tabs = layout(gap=4)
        self.filters = QButtonGroup(self)
        self.tabs = {}
        for name in ("All", "Active", "Paused", "Completed", "Error"):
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

    def paste(self):
        self.link.setText(QApplication.clipboard().text().strip())
        self.link.setFocus()

    def choose(self):
        path = QFileDialog.getExistingDirectory(self, "Save new downloads to", self.engine.folder)
        if path:
            self.engine.folder = path
            self.engine.save()
            self.refresh()

    def add(self):
        try:
            self.engine.add(self.link.text())
        except (OSError, ValueError, RuntimeError) as exc:
            QMessageBox.warning(self, "Cannot start download", str(exc))
            return
        self.link.clear()
        self.tabs["All"].setChecked(True)
        self.refresh()
        self.scroll.verticalScrollBar().setValue(0)

    def action(self, key):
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
        self.path.setToolTip(e.folder)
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
            b.setVisible(name != "Error" or counts[name] > 0 or b.isChecked())
        self.graph.samples.append(down)
        self.graph.update()
        for w, rate in zip(self.rates, (down, up)):
            w.setText(size(rate)+"/s")
        self.empty.setVisible(not shown)
        self.scroll.setVisible(bool(shown))
        self.heading.setText("No transfers here" if e.jobs else "Ready to download")
        self.hint.setText("Select All to see every transfer." if e.jobs else "Paste a magnet link above and choose where to save your files.")


if __name__ == "__main__":
    app = QApplication(sys.argv)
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
    window.show()
    sys.exit(app.exec())
