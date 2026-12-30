# -*- coding: utf-8 -*-
""" cevidbtool - manage lists on CeviDB groups

Copyright 2014, Nicola Chiapolini v/o Carbon, carbon@cevi.ch

License: GNU General Public License version 3,
         or (at your option) any later version.


filedict.py -- classes to read and write xlsx files

"""

import openpyxl

def row2person(row):
    """ create data dict from list of Cells

    Parameters
    ----------
    row : list of Cell objects
        cells from a row single row

    Returns
    -------
    data : dict
        dictionary mapping column letter ("A", "CB", ...) to values

    """
    data      = {}
    for c in row:
        data[c.column] = c.value
    return data

def person_sort_key(pers_id, last_name):
    """ key to sort persons by last name

    Parameters
    ----------
    pers_id : string or int
        id of person (used to break ties, compared numerically)
    last_name : any
        value from the last name column

    Returns
    -------
    key : tuple
        persons without a last name sort last,
        names are compared case-insensitively

    """
    name = "" if last_name is None else str(last_name).strip()
    return (name == "", name.casefold(), int(pers_id))

def is_formula_like(value):
    """ True for strings a spreadsheet program could interpret as formula """
    return isinstance(value, str) and value.startswith(
        ("=", "+", "-", "@", "\t", "\r"))

def to_coord(col, row):
    """ create coordinate string from column letter/number and row number

    Parameters
    ----------
    col : string or int
        if string column letter ("A", "CB", ...); if integer column number
    row : int
        row number

    Returns
    -------
    coord : string
        string corresponding to coordinate ("A1")

    """
    if type(col) == int:
        col = openpyxl.utils.get_column_letter(col)
    return "{0}{1}".format(col, row)

class FileFormatError(ValueError):
    """ the uploaded file does not match the configuration """


class XlsxReader(object):
    """ Class to read xlsx file with person data from CeviDB """

    def __init__(self, config, filename):
        """ initialise reader object

        Parameters
        ----------
        config : cevidblib.config.Settings object
            configuration for file to read
        filename : string
            filename to load (including path)

        """
        self._cfg = config
        try:
            self._wb = openpyxl.load_workbook(filename)
        except Exception as e:
            raise FileFormatError(
                "Not a valid xlsx file (xls, csv and damaged files are not supported)") from e
        self._start_persons = self._cfg.header_lines+1

        col_key = self._cfg.get_column_key("id")
        self._persons = {}
        row = self._start_persons
        while True:
            pers_id = str(self.active[to_coord(col_key, row)].value)
            try:
                int(pers_id)
            except (ValueError, TypeError):
                break
            if pers_id in self._persons:
                raise FileFormatError(
                    "Duplicate id %s in row %d (first seen in row %d)"
                    % (pers_id, row, self._start_persons+list(self._persons).index(pers_id)))
            selection = {
                    "min_col": self._cfg.column_keys[0],
                    "max_col": self._cfg.column_keys[-1],
                    "min_row": row,
                    "max_row": row
                    }
            person = row2person(next(self.active.iter_rows(**selection)))
            self._persons[pers_id] = person
            row += 1
        self._start_footer = row
        self._check_rows_after_persons(col_key)

    def _check_rows_after_persons(self, id_col):
        """ the person block must end in the footer, not in a bad id

        Raises
        ------
        FileFormatError
            if a row after the footer has data, which means a row in
            the person block has an empty or non-numeric id
        """
        first_bad = self._start_footer + self._cfg.footer_lines
        for row in self.active.iter_rows(min_row=first_bad,
                                         min_col=self._cfg.column_keys[0],
                                         max_col=self._cfg.column_keys[-1]):
            if any(c.value not in (None, "") for c in row):
                raise FileFormatError(
                    "Unexpected data in row %d: expected the person list to end "
                    "at row %d. Check for an empty or non-numeric id in column %s."
                    % (row[0].row, self._start_footer-1,
                       openpyxl.utils.get_column_letter(id_col)))

    def cell(self, cell):
        """ read value from cell at given coordinates

        Parameters
        ----------
        cell: string
            cell coordinates
        """
        return self._wb.active[cell].value

    @property
    def active(self):
        """ active sheet """
        return self._wb.active

    @property
    def start_persons(self):
        """ row number of first row containing persons """
        return self._start_persons

    @property
    def start_footer(self):
        """ row number of first row from footer """
        return self._start_footer

    @property
    def persons(self):
        """ dictionary with person data """
        return self._persons


class XlsxWriter(object):
    """ class to write CeviDB data into xlsx File

    while copying header and footer
    """

    def __init__(self, config, new_name, reader):
        """ initialise writer object

        Parameters
        ----------
        config : cevidblib.config.Settings object
            configuration for file to write (and read)
        new_name : string
            filename for new file (including path)
        reader : XlsxReader object
            reader object with  old file loaded
        """
        self._cfg = config
        self._wb = openpyxl.Workbook()
        self._filename = new_name
        self._old_file = reader

        self._start_persons = self._cfg.header_lines+1
        self._start_footer = -1

    def copy_cell(self, src, dst=None):
        """ copy cell content and formating

        Parameters
        ----------
        src : string
            coordinates of source cell
        dst : string
            coordinates of destination cell
        """
        if dst == None:
            dst = src
        self._wb.active[dst].value = self._old_file.active[src].value
        try:
            self._wb.active[dst].style = self._old_file.active[src].style
        except ValueError:
            pass

    def copy_header(self):
        """ copy all header cells

        the header cells are defined by the loaded configuration
        """
        for row in range(1,self._start_persons):
            for col in self._cfg.column_keys:
                self.copy_cell(to_coord(col, row))

    def copy_footer(self):
        """ copy all footer cells

        the footer cells are defined by start_footer and
        the number of footer_lines. footer_lines is set in the
        configuration file, start_footer is calculated at the
        end of write_persons() from the number of header an
        person rows.

        Raises
        ------
        RuntimeError
            if start_footer has not been initialised or
            is invalid (is smaller then start_persons)

        """
        if self._start_footer < self._start_persons:
            raise RuntimeError("start of footer not defined")
        old_footer_start = self._old_file.start_footer
        old_footer_rows = list(range(old_footer_start,
                old_footer_start+self._cfg.footer_lines))
        new_footer_rows = list(range(self._start_footer,
                self._start_footer+self._cfg.footer_lines))
        for old_row, new_row in zip(old_footer_rows, new_footer_rows):
            for col in self._cfg.column_keys:
                new_cell = to_coord(col, new_row)
                old_cell = to_coord(col, old_row)
                self.copy_cell(old_cell, new_cell)

    def write_persons(self, persons):
        """ write person data to file

        Parameters
        ----------
        persons: dict
            dictionary with person data

        """
        # sort by last name (case-insensitive), persons without a
        # last name last, ties are broken by numeric id
        sort_col = self._cfg.get_column_key("last_name")
        sorted_ids = sorted(
            persons, key=lambda p_id: person_sort_key(p_id, persons[p_id][sort_col]))
        # write data for all persons to file (sorted)
        for nr, pers_id in enumerate(sorted_ids):
            row = nr+self._start_persons
            pers_data = persons[pers_id]
            # process data columns
            for col in self._cfg.column_keys:
                val = pers_data[col]
                # recreate formulas
                col_config = self._cfg.columns[col]
                if col_config.group == "formula":
                    val = col_config.value.format(row=row, col=col)
                # write data
                cell = self._wb.active[to_coord(col, row)]
                cell.value = val
                if col_config.group == "person" and is_formula_like(val):
                    # values from the DB must never become live formulas
                    cell.data_type = "s"
        self._start_footer = self._start_persons+len(persons)

    def fill(self, persons):
        """ helper function to fill a file

        calls the individual functions to copy header and footer
        and write person data

        Parameters
        ----------
        persons: dict
            dictionary with person data

        """
        self.copy_header()
        self.write_persons(persons)
        self.copy_footer()

    def save(self):
        """ save new workbook to file

        additionally freezes view below header and after column set in config
        """
        self._wb.active.freeze_panes = self._wb.active[
                    to_coord(self._cfg.freeze_column, self._start_persons)
                ]
        self._wb.save(self._filename)

