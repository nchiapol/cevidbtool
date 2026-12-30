# -*- coding: utf-8 -*-
""" cevidbtool - manage lists on CeviDB groups

Copyright 2014, Nicola Chiapolini v/o Carbon, carbon@cevi.ch

License: GNU General Public License version 3,
         or (at your option) any later version.


config.py - classes to manage configuration

"""
import configparser
from urllib.parse import urlsplit
import openpyxl


class ConfigError(Exception):
    """ the config file is missing, incomplete or invalid """


class ColConfig(object):
    """ object to represent column configuration

    each column belongs to a groupd and has an optional value
    the group is defined based on the optional value.
    Possible groups are:
        data: columns with no pre-defined value,
              the content of these cells should be conserved on updates
        formula: columns with a pre-defined value starting with '='
                 the content of these cells is set to the formula
                   on each update
        person: columns with a pre-defined value NOT starting with '='
                the value stored must correpond to the attribute of
                  a person in the DB
                the content of these cells is filled with the
                  corresponding attribute from the database
    """

    def __init__(self, _group, _value=""):
        """ initialise column object

        Parameters
        ----------
        _group : string
            one of ["data", "formula", "person"] (see docs for class)

        """
        self.group = _group
        self.value = _value

class Settings(object):
    """ object representing the config file

    The object is initialised from a file.

    """

    def __init__(self, filename):
        """ read config file and initialise object

        Parameters
        ----------
        filename : string
            path and name of the config file to read

        Raises
        ------
        ConfigError
            if the config file could not be read, an entry is missing
            or invalid, or the id or last_name column is not defined

        """
        self._filename = filename
        self._parser = configparser.RawConfigParser()
        try:
            loaded = self._parser.read(filename, encoding="utf-8")
        except (configparser.Error, UnicodeError) as e:
            raise ConfigError("%s: cannot parse file (%s)" % (filename, e)) from e
        if len(loaded) == 0:
            raise ConfigError("%s: failed to load config file" % filename)

        # parse simple config values
        self.db_url       = self._get("db", "url")
        parts = urlsplit(self.db_url)
        if parts.scheme != "https" or not parts.netloc:
            raise ConfigError("%s: [db] url must be an https:// url, got '%s'"
                              % (filename, self.db_url))
        self.api_token    = self._get("db", "api_token")
        self.group_id     = self._get("db", "groupid", int)
        self.header_lines = self._get("file", "headerlines", int)
        self.footer_lines = self._get("file", "footerlines", int)
        self.freeze_column = self._get("file", "freezecolumn")
        for name, value in (("headerlines", self.header_lines),
                            ("footerlines", self.footer_lines)):
            if value < 0:
                raise ConfigError("%s: [file] %s must not be negative"
                                  % (filename, name))
        self._column_index(self.freeze_column, "[file] freezecolumn")

        # parse row config
        #   create dictionary with column objects
        #   {'A' : <<ColConfig Object>>, 'B' : <<...}
        col_def = {}
        if not self._parser.has_section("rows"):
            raise ConfigError("%s: missing section [rows]" % filename)
        for row in self._parser.items("rows"):
            group = "data"
            if len(row[1]) > 0:
                if row[1][0] == "=":
                    group = "formula"
                else:
                    group = "person"
            index = self._column_index(row[0], "[rows] entry")
            col_def[index] = ColConfig(group, row[1])
        self.columns = col_def

        #   create list of column keys: ['A', 'B', ...]
        self.column_keys = list(self.columns.keys())
        self.column_keys.sort()

        #   create list with pairs containing (key, name)
        #   for all person columns: [('A', 'id'), ('B', 'last_name'), ...]
        self.pers_cols = []
        for key, item in self.columns.items():
            if item.group == "person":
                self.pers_cols.append((key, item.value))

        for required in ("id", "last_name"):
            if required not in [v for _, v in self.pers_cols]:
                raise ConfigError("%s: no column with value '%s' in [rows]"
                                  % (filename, required))

    def _get(self, section, option, convert=str):
        """ read a required option, raising ConfigError on any problem """
        try:
            value = self._parser.get(section, option).strip()
        except configparser.NoSectionError:
            raise ConfigError("%s: missing section [%s]"
                              % (self._filename, section)) from None
        except configparser.NoOptionError:
            raise ConfigError("%s: missing option '%s' in section [%s]"
                              % (self._filename, option, section)) from None
        if value == "":
            raise ConfigError("%s: option '%s' in section [%s] is empty"
                              % (self._filename, option, section))
        try:
            return convert(value)
        except ValueError:
            raise ConfigError("%s: option '%s' in section [%s] must be a number, got '%s'"
                              % (self._filename, option, section, value)) from None

    def _column_index(self, letter, what):
        """ convert column letter to index, raising ConfigError if invalid """
        try:
            return openpyxl.utils.column_index_from_string(letter)
        except ValueError:
            raise ConfigError("%s: %s '%s' is not a valid column letter"
                              % (self._filename, what, letter)) from None

    def get_column_key(self, value):
        """ find key for column with given pre-defined value

        Parameters
        ----------
        value : string
            pre-defined value to look for (usually attribute from DB)

        Raises
        ------
        ValueError
            if no column has the pre-defined value searched for

        """
        for key, item in self.columns.items():
            if item.value == value:
                return key
        raise ValueError(value+" not found in configuration")

