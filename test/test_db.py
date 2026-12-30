import unittest
from unittest import mock

import requests

from dbtool.cevidblib.db import CeviDB, CeviDBError


def person(pid, last):
    return {"id": str(pid), "type": "people",
            "attributes": {"last_name": last, "first_name": "X"}}


def role(rid, pid):
    return {"id": str(rid), "type": "roles", "attributes": {"person_id": pid}}


def response(body, status=200, reason="OK"):
    res = mock.Mock(spec=requests.Response)
    res.ok = status < 400
    res.status_code = status
    res.reason = reason
    res.json.return_value = body
    return res


class CeviDBTest(unittest.TestCase):

    def setUp(self):
        self.session = requests.Session()
        self.session.get = mock.Mock()
        self.db = CeviDB("tok", "https://db.example.org/", self.session)

    def test_headers(self):
        self.assertEqual(self.session.headers["X-TOKEN"], "tok")
        self.assertEqual(self.session.headers["Content-Type"],
                         "application/vnd.api+json")

    def test_members_follow_pages_and_deduplicate(self):
        self.session.get.side_effect = [
            response({"data": [role(1, 5), role(2, 7)],
                      "included": [person(5, "A"), person(7, "B")],
                      "links": {"next": "/api/roles?page[number]=2"}}),
            response({"data": [role(3, 5)], "included": [person(5, "A")]}),
        ]
        members = self.db.get_group_members(42)
        self.assertEqual([m["id"] for m in members], ["5", "7"])
        self.assertEqual(members[0]["last_name"], "A")
        first, second = self.session.get.call_args_list
        self.assertEqual(first.args[0], "https://db.example.org/api/roles")
        self.assertEqual(first.kwargs["params"]["filter[group_id]"], 42)
        self.assertEqual(second.args[0],
                         "https://db.example.org/api/roles?page[number]=2")
        self.assertIsNone(second.kwargs["params"])

    def test_error_response(self):
        self.session.get.return_value = response(
            {"errors": [{"detail": "Access denied"}]}, 403, "Forbidden")
        with self.assertRaisesRegex(CeviDBError, "403.*Access denied"):
            self.db.get_group_members(1)

    def test_connection_error(self):
        self.session.get.side_effect = requests.ConnectionError("down")
        with self.assertRaises(CeviDBError):
            self.db.get_group_members(1)

    def test_empty_group(self):
        self.session.get.return_value = response({"data": [], "included": []})
        with self.assertRaisesRegex(CeviDBError, "No members"):
            self.db.get_group_members(1)

    def test_unreadable_member(self):
        self.session.get.return_value = response(
            {"data": [role(1, 5)], "included": []})
        with self.assertRaises(CeviDBError):
            self.db.get_group_members(1)


if __name__ == "__main__":
    unittest.main()
