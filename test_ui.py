import tempfile
import unittest

from test_flow import LOCAL
from thezuk import QApplication, Window, Engine


class Controls(unittest.TestCase):
    def test_controls(self):
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as root:
            engine = Engine(root, root, LOCAL)
            w = Window(engine)
            w.show()
            app.clipboard().setText("magnet:?xt=urn:btih:" + "1"*40 + "&dn=Test")
            w.paste()
            w.link.returnPressed.emit()
            app.processEvents()
            row = next(iter(w.rows.values()))
            row.toggle.click()
            self.assertEqual(row.toggle.text(), "Resume")
            w.tabs["Active"].click()
            self.assertTrue(row.isHidden())
            w.tabs["Paused"].click()
            self.assertFalse(row.isHidden())
            row.toggle.click()
            self.assertTrue(row.isHidden())
            w.close()
            engine.close()

    def test_choose_filter_and_link_review(self):
        from thezuk import FilePicker, Qt
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as root:
            e = Engine(root, root, LOCAL)
            w = Window(e)
            link = "magnet:?xt=urn:btih:" + "3"*40 + "&dn=Test%20file"
            self.assertFalse(w.offer("file:///example"))
            self.assertTrue(w.offer(link))
            self.assertEqual(w.link.text(), link)
            self.assertFalse(e.jobs)
            w.select_files.click()
            self.assertEqual(w.download.text(), "Get file list")
            w.download.click()
            self.assertTrue(next(iter(e.jobs.values()))["choose"])
            picker = FilePicker(w, [(0, "hello", 80), (1, "world", 40)], root)
            picker.free = 55
            picker.update_total()
            self.assertFalse(picker.start.isEnabled())
            picker.filter_files("HELLO")
            picker.mark(Qt.Unchecked)
            self.assertEqual(picker.indexes, {1})
            self.assertTrue(picker.start.isEnabled())
            picker.close()
            w.close()
            e.close()

    def test_local_demo(self):
        import time
        from pathlib import Path
        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as root:
            e = Engine(root, root, LOCAL)
            w = Window(e)
            w.show()
            w.try_demo.click()
            demo = w.lab.demo
            folder = Path(demo.temp.name)
            self.assertEqual(demo.connected, 1)
            w.lab.add_peer.click()
            self.assertEqual(demo.connected, 2)
            end = time.monotonic() + 40
            while w.lab.timer.isActive() and time.monotonic() < end:
                app.processEvents()
                time.sleep(.05)
            self.assertIn("Complete.", w.lab.message.text())
            self.assertEqual(w.lab.map.cells, [1] * 384)
            target = Path(demo.engine.jobs[demo.key]["path"]) / demo.source.name
            self.assertEqual(target.read_bytes(), demo.source.read_bytes())
            self.assertEqual(e.jobs, {})
            w.lab.stop()
            self.assertFalse(folder.exists())
            w.close()
            e.close()
