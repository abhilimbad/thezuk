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
