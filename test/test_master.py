import os
import shutil
import tempfile
import unittest
from unittest import mock

import openpyxl

from dbtool.cevidblib.config import Settings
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


if __name__ == "__main__":
    unittest.main()
