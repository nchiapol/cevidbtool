# -*- coding: utf-8 -*-
""" cevidbtool - manage lists on CeviDB groups

Copyright 2014, Nicola Chiapolini v/o Carbon, carbon@cevi.ch

License: GNU General Public License version 3,
         or (at your option) any later version.


test_config.py -- test cases for cevidblib.config

"""
import os
import tempfile
import unittest
import dbtool.cevidblib.config as cfg
from . import data_path

class ConfigTesterNoFixture(unittest.TestCase):

    def test_file_open(self):
        with self.assertRaises(cfg.ConfigError):
            settings = cfg.Settings("not_exisiting_file.ini")

class ConfigTesterInvalid(unittest.TestCase):

    def load(self, replace=None, drop=None, add=""):
        with open(data_path("test.ini"), encoding="utf-8") as f:
            text = f.read()
        if replace:
            self.assertIn(replace[0], text)
            text = text.replace(*replace)
        if drop:
            text = "".join(l for l in text.splitlines(True)
                           if not l.startswith(drop))
        with tempfile.TemporaryDirectory() as tmp:
            name = os.path.join(tmp, "bad.ini")
            with open(name, "w", encoding="utf-8") as f:
                f.write(text + add)
            return cfg.Settings(name)

    def assertConfigError(self, text, **kwargs):
        with self.assertRaises(cfg.ConfigError) as ctx:
            self.load(**kwargs)
        self.assertIn(text, str(ctx.exception))

    def test_url_must_be_https(self):
        self.assertConfigError("must be an https:// url",
                               replace=("url = https://", "url = http://"))

    def test_missing_option(self):
        self.assertConfigError("missing option 'groupid'", drop="groupid")

    def test_missing_section(self):
        self.assertConfigError("missing section [file]",
                               replace=("[file]", "[other]"))

    def test_invalid_number(self):
        self.assertConfigError("must be a number, got 'abc'",
                               replace=("groupid = 42", "groupid = abc"))

    def test_invalid_column_letter(self):
        self.assertConfigError("not a valid column letter", add="1 = id\n")

    def test_missing_id_column(self):
        self.assertConfigError("no column with value 'id'",
                               replace=("c = id", "c ="))

    def test_unparsable_file(self):
        self.assertConfigError("cannot parse", add="no section header\n[x\n")

class ConfigTesterFixture(unittest.TestCase):

    @classmethod
    def setUpClass(self):
        self.settings = cfg.Settings(data_path("test.ini"))

    def test_simple_config(self):
        self.assertEqual(self.settings.db_url, "https://cevi.puzzle.ch/")
        self.assertEqual(self.settings.api_token, "test-token")
        self.assertEqual(self.settings.group_id, 42)
        self.assertEqual(self.settings.header_lines, 4)
        self.assertEqual(self.settings.footer_lines, 0)
        self.assertEqual(self.settings.freeze_column, "D")

    def test_column_config(self):
        keys_expected = [1, 2, 3, 4, 5, 6, 7]
        group_expected = {1: "person", 2: "person", 3: "person",
                          4: "data", 5: "data", 6: "data", 7: "formula"}
        value_expected = {1: "last_name", 2: "first_name", 3: "id",
                4: "", 5: "", 6: "", 7: "=SUM(D{row}:F{row})"}
        self.assertCountEqual(list(self.settings.columns.keys()), keys_expected)
        for key in keys_expected:
            col = self.settings.columns[key]
            self.assertIsInstance(col, cfg.ColConfig)
            self.assertEqual(col.group, group_expected[key])
            self.assertEqual(col.value, value_expected[key])
        self.assertListEqual(self.settings.column_keys, keys_expected )
        self.assertEqual(len(self.settings.pers_cols), 3)
        for pair in self.settings.pers_cols:
            self.assertEqual(pair[1], value_expected[pair[0]])

    def test_get_column_key(self):
        self.assertEqual(self.settings.get_column_key("id"), 3)
        with self.assertRaises(ValueError):
            self.settings.get_column_key("town")

if __name__ == "__main__":
    unittest.main()
