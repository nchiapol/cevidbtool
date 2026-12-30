# -*- coding: utf-8 -*-
""" cevidbtool - manage lists on CeviDB groups

Copyright 2014, Nicola Chiapolini v/o Carbon, carbon@cevi.ch

License: GNU General Public License version 3,
         or (at your option) any later version.


db.py -- client for the hitobito JSON:API

https://github.com/hitobito/hitobito/blob/master/doc/developer/common/api/json_api.md

"""

from urllib.parse import urlsplit, urlunsplit

import requests

MEDIA_TYPE = "application/vnd.api+json"
PAGE_SIZE = 200
TIMEOUT = 30


class CeviDBError(Exception):
    """ error while talking to the database """


class CeviDB(object):
    """ client for the hitobito JSON:API

    authenticates with a service token or a personal access token
    (sent in the X-TOKEN header)
    """

    def __init__(self, token, db_root, session=None):
        """ initialise connection settings

        Parameters
        ----------
        token : string
            service token or personal access token
        db_root : string
            base url of the database
        session : requests.Session
            session used for requests (default: new session)

        """
        self._db_root = db_root.rstrip("/")
        root = urlsplit(self._db_root)
        if root.scheme != "https" or not root.netloc:
            raise CeviDBError("Database url must be an https:// url")
        self._netloc = root.netloc
        self._session = session or requests.Session()
        self._session.headers.update({
            "X-TOKEN": token,
            "Accept": MEDIA_TYPE,
            "Content-Type": MEDIA_TYPE,
        })

    def get_pages(self, endpoint, params=None):
        """ get all pages of a list endpoint

        Parameters
        ----------
        endpoint : string
            path below the database root, e.g. "/api/roles"
        params : dict
            query parameters

        Returns
        -------
        data, included : list, list
            the "data" and "included" entries of all pages

        Raises
        ------
        CeviDBError
            if a request fails or the response is not valid JSON:API

        """
        url = self._db_root + endpoint
        params = dict(params or {})
        params["page[size]"] = PAGE_SIZE
        data, included = [], []
        while url:
            try:
                # redirects are not followed: they could send the token elsewhere
                res = self._session.get(url, params=params, timeout=TIMEOUT,
                                        allow_redirects=False)
            except requests.RequestException as e:
                raise CeviDBError(f"Request failed: {e}") from e
            if 300 <= res.status_code < 400:
                raise CeviDBError(
                    f"Database returned an unexpected redirect ({res.status_code})")
            if not res.ok:
                raise CeviDBError(self._error_message(res))
            try:
                body = res.json()
                data.extend(body["data"])
                included.extend(body.get("included") or [])
                url = (body.get("links") or {}).get("next")
            except (ValueError, KeyError, TypeError, AttributeError) as e:
                raise CeviDBError("Unexpected response from database") from e
            # the next link already contains all query parameters
            params = None
            if url:
                url = self._same_host_url(url)
        return data, included

    def _same_host_url(self, url):
        """ resolve a "next" link, accepting only links to the database host

        The scheme is always taken from the database url, so a link
        generated as http:// behind a proxy cannot downgrade the connection.
        """
        parts = urlsplit(url)
        if parts.netloc and parts.netloc != self._netloc:
            raise CeviDBError("Database returned a link to a different host")
        return urlunsplit(
            ("https", self._netloc, parts.path, parts.query, parts.fragment))

    @staticmethod
    def _error_message(res):
        """ create message from a failed response """
        try:
            errors = res.json()["errors"]
            detail = "; ".join(
                e.get("detail") or e.get("title", "") for e in errors)
        except (ValueError, KeyError, TypeError, AttributeError):
            detail = res.reason
        return f"Database returned {res.status_code}: {detail}"

    def get_group_members(self, group_id):
        """ get all people with a current role in a group

        Parameters
        ----------
        group_id : int
            id of group to retrieve

        Returns
        -------
        people : list of dicts
            one dict per person (no duplicates): the attributes of
            the person plus the key "id" (string)

        """
        roles, included = self.get_pages("/api/roles", {
            "filter[group_id]": group_id,
            "include": "person",
            "sort": "id",
        })
        if not roles:
            raise CeviDBError(
                f"No members found in group {group_id} "
                "(wrong group id, or group not covered by the API token)")
        people = {}
        for entry in included:
            if entry.get("type") == "people":
                person = dict(entry["attributes"])
                person["id"] = str(entry["id"])
                people[person["id"]] = person
        member_ids = {str(r["attributes"]["person_id"]) for r in roles}
        missing = member_ids - people.keys()
        if missing:
            raise CeviDBError(
                f"No access to {len(missing)} member(s) of group {group_id}")
        return [people[i] for i in sorted(member_ids)]
