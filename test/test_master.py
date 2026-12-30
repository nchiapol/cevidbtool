import os
import shutil
import tempfile
import unittest
from unittest import mock

import openpyxl

from dbtool.cevidblib.config import Settings
from dbtool.cevidblib.filedict import FileFormatError
from dbtool.cevidblib.master import Master
from . import data_path


class MasterTest(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.file = os.path.join(self.tmp.name, "data.xlsx")
        shutil.copy(data_path("test.xlsx"), self.file)
        self.cfg = Settings(data_path("test.ini"))
        self.db = mock.Mock()

    def tearDown(self):
        self.tmp.cleanup()

    def rows(self):
        ws = openpyxl.load_workbook(self.file).active
        return [(ws.cell(r, 1).value, ws.cell(r, 2).value, ws.cell(r, 3).value)
                for r in range(5, 9)]

    def test_update_sorted_and_new_person(self):
        self.db.get_group_members.return_value = [
            {"id": "1", "last_name": "Jemand", "first_name": "Neu"},
            {"id": "4", "last_name": "Allererste", "first_name": "Eine"},
        ]
        Master(self.cfg, db=self.db).run(self.file)
        self.db.get_group_members.assert_called_once_with(42)
        # sorted by last name; columns: A last name, B first name, C id
        rows = self.rows()
        names = [r[0] for r in rows]
        self.assertEqual(names, sorted(names))
        self.assertEqual(rows[0], ("Allererste", "Eine", 4))
        self.assertIn(("Jemand", "Neu", 1), rows)

    def test_file_untouched_on_db_error(self):
        self.db.get_group_members.side_effect = RuntimeError("boom")
        with open(self.file, "rb") as f:
            before = f.read()
        with self.assertRaises(RuntimeError):
            Master(self.cfg, db=self.db).run(self.file)
        with open(self.file, "rb") as f:
            self.assertEqual(f.read(), before)

    def test_db_values_never_become_formulas(self):
        evil = '=HYPERLINK("https://evil.example","x")'
        self.db.get_group_members.return_value = [
            {"id": "4", "last_name": "Meier", "first_name": evil}]
        Master(self.cfg, db=self.db).run(self.file)
        ws = openpyxl.load_workbook(self.file).active
        cells = [c for row in ws.iter_rows() for c in row if c.value == evil]
        self.assertEqual(len(cells), 1)
        self.assertEqual(cells[0].data_type, "s")
        # formula columns configured in the .ini still work
        self.assertEqual(ws.cell(cells[0].row, 7).data_type, "f")

    def modify(self, func):
        wb = openpyxl.load_workbook(self.file)
        func(wb.active)
        wb.save(self.file)

    def run_expect_format_error(self):
        with self.assertRaises(FileFormatError) as ctx:
            Master(self.cfg, db=self.db).run(self.file)
        self.db.get_group_members.assert_not_called()
        return str(ctx.exception)

    def test_invalid_file(self):
        with open(self.file, "wb") as f:
            f.write(b"not a zip")
        self.assertIn("Not a valid xlsx", self.run_expect_format_error())

    def test_duplicate_id(self):
        self.modify(lambda ws: ws.cell(6, 3).__setattr__("value", ws.cell(5, 3).value))
        self.assertIn("Duplicate id", self.run_expect_format_error())

    def test_bad_id_in_middle(self):
        self.modify(lambda ws: ws.cell(6, 3).__setattr__("value", "n/a"))
        self.assertIn("row 6", self.run_expect_format_error())


if __name__ == "__main__":
    unittest.main()
