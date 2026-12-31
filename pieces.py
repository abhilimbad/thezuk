from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QColor, QPainter
from PySide6.QtWidgets import QWidget


class PieceMap(QWidget):
    """Bin adjacent pieces into at most 384 cells, keeping partial work visible."""
    def __init__(self):
        super().__init__()
        self.setFixedHeight(84)
        self.setAccessibleName("Live torrent piece map")
        self.setToolTip("Blue indicates verified pieces. Gold indicates pieces in progress. "
                        "Pale cells have no downloaded data. Large torrents group adjacent pieces.")
        self.cells = []

    def display(self, status, handle):
        pieces = status.pieces
        n = len(pieces)
        count = min(n, 384)
        active = {p["piece_index"] * count // n for p in handle.get_download_queue()
                  if n and 0 <= p["piece_index"] < n}
        self.cells = []
        for i in range(count):
            start = (i*n + count-1) // count
            end = ((i+1)*n + count-1) // count
            fraction = pieces[start:end].count(True) / (end-start)
            self.cells.append(-1 if i in active and fraction < 1 else fraction)
        self.update()
        return f"{status.num_pieces:,} / {n:,} pieces verified" if n else "Waiting for the file list"

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing)
        painter.setPen(Qt.NoPen)
        columns = min(len(self.cells), 64)
        if not columns:
            return
        rows = (len(self.cells)+columns-1) // columns
        dx, dy = self.width()/columns, self.height()/rows
        for i, fraction in enumerate(self.cells):
            if fraction < 0:
                color = QColor("#f9b92d")
            elif fraction == 0:
                color = QColor("#e5ebf7")
            else:
                color = QColor.fromHsv(208 + (i % columns)*18//columns,
                                       int(80+125*fraction), 239)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF((i % columns)*dx, (i // columns)*dy,
                                           dx-2, dy-2), 2, 2)
