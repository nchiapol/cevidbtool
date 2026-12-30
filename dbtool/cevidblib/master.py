# -*- coding: utf-8 -*-
""" cevidbtool - manage lists on CeviDB groups

Copyright 2014, Nicola Chiapolini v/o Carbon, carbon@cevi.ch

License: GNU General Public License version 3,
         or (at your option) any later version.

master.py -- main class coordinating db-query and file update

"""

from .filedict import XlsxReader, XlsxWriter
from .db import CeviDB


class Master(object):
    """ coordinates reading the file, querying the DB and writing """

    def __init__(self, settings, db=None):
        """ initilise settings and attributes

        Parameters
        ----------
        settings : cevidblib.config.Settings object
            configuration for file to process
        db : CeviDB object
            connection to use (default: created from settings)

        """
        self._cfg = settings
        self._db = db

    @property
    def cfg(self):
        """ object representing loaded configuration """
        return self._cfg

    def update_persons(self, list_file, list_db):
        """ merge person data from file and db

        updates the data in list_file:
            * update person-fields with latest values from DB
            * do not change other fields of existing persons
            * add new rows for new persons in DB list_db
            * keep all data on persons not in  list_db anymore

        Parameters
        ----------
        list_file : dict of dicts
            dictionary with data from file
        list_db : list of dicts
            list with data from DB query

        Returns
        -------
        Nothing, the list_file object is modified

        """
        for row_db in list_db:
            pers_id = row_db['id']
            try:
                row_file = list_file[pers_id]
            except KeyError:
                row_file = {key: "" for key in self._cfg.column_keys}
                list_file[pers_id] = row_file
            for key, field in self.cfg.pers_cols:
                value = row_db.get(field)
                if field == "id":
                    value = int(value)
                row_file[key] = value

    def run(self, filename):
        """ update file with the current data from the DB

        the file is only overwritten once all data was fetched
        and the new file is complete.

        Parameters
        ----------
        filename: string
            file to update (including path)

        """
        reader = XlsxReader(self.cfg, filename)
        persons_file = reader.persons

        db = self._db or CeviDB(self._cfg.api_token, self._cfg.db_url)
        persons_db = db.get_group_members(self._cfg.group_id)

        self.update_persons(persons_file, persons_db)

        writer = XlsxWriter(self.cfg, filename, reader)
        writer.fill(persons_file)
        writer.save()
