import pathlib
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
HTML = (ROOT / "index.html").read_text(encoding="utf-8")

class DemoSmokeTests(unittest.TestCase):
    def test_all_five_workflows_exist(self):
        for tab in ("inventory", "dashboard", "clean", "analysis", "tickets"):
            with self.subTest(tab=tab):
                self.assertIn(f'id="{tab}"', HTML)

    def test_csv_uploads_and_exports_exist(self):
        for field in ("salesFile", "customersFile", "fashionFile", "ticketsFile"):
            with self.subTest(field=field):
                self.assertIn(f'id="{field}"', HTML)
        self.assertIn("ordersExport", HTML)
        self.assertIn("cleanExport", HTML)
        self.assertIn("missingExport", HTML)

    def test_disclosures_and_local_processing(self):
        self.assertIn("ليست بيانات عميل", HTML)
        self.assertIn("ليس نموذجاً مدرّباً", HTML)
        self.assertIn("URL.createObjectURL", HTML)
        self.assertIn("window.print()", HTML)

    def test_mobile_rtl_and_accessibility_basics(self):
        self.assertIn('dir="rtl"', HTML)
        self.assertIn("@media(max-width:600px)", HTML)
        self.assertIn("aria-label=", HTML)

if __name__ == "__main__":
    unittest.main()
