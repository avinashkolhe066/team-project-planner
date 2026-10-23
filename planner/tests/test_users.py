from planner.errors import NotFound, ValidationError

from .base import PlannerTestCase


class UserTests(PlannerTestCase):
    def test_create_and_describe(self):
        uid = self.make_user()
        info = self.call(self.users.describe_user, {"id": uid})
        self.assertEqual(info["name"], "alice")
        self.assertEqual(info["display_name"], "Alice")
        self.assertIn("creation_time", info)

    def test_unique_name(self):
        self.make_user()
        self.assertRejected(self.users.create_user,
                            {"name": "alice", "display_name": "Other"}, ValidationError)

    def test_length_limits(self):
        for field in ("name", "display_name"):
            payload = {"name": "a", "display_name": "b"}
            payload[field] = "x" * 65
            self.assertRejected(self.users.create_user, payload, ValidationError)
        self.make_user("x" * 64, "y" * 64)  # exactly 64 is fine

    def test_invalid_requests(self):
        for payload in ({}, {"name": "a"}, {"name": "", "display_name": "b"},
                        {"name": 5, "display_name": "b"}):
            self.assertRejected(self.users.create_user, payload, ValidationError)
        with self.assertRaises(ValidationError):
            self.users.create_user("not json")
        with self.assertRaises(ValidationError):
            self.users.create_user("[1, 2]")

    def test_list_users(self):
        self.assertEqual(self.call(self.users.list_users), [])
        self.make_user("a", "A")
        self.make_user("b", "B")
        names = [u["name"] for u in self.call(self.users.list_users)]
        self.assertEqual(names, ["a", "b"])

    def test_describe_missing_user(self):
        self.assertRejected(self.users.describe_user, {"id": "nope"}, NotFound)
        self.assertRejected(self.users.describe_user, {}, ValidationError)

    def test_update_display_name(self):
        uid = self.make_user()
        self.call(self.users.update_user,
                  {"id": uid, "user": {"name": "alice", "display_name": "New"}})
        self.assertEqual(self.call(self.users.describe_user, {"id": uid})["display_name"], "New")

    def test_update_rules(self):
        uid = self.make_user()
        self.assertRejected(self.users.update_user,
                            {"id": uid, "user": {"name": "bob"}}, ValidationError)
        self.assertRejected(self.users.update_user,
                            {"id": uid, "user": {"display_name": "x" * 129}}, ValidationError)
        self.call(self.users.update_user,
                  {"id": uid, "user": {"display_name": "x" * 128}})  # update allows 128
        self.assertRejected(self.users.update_user,
                            {"id": uid, "user": {"display_name": " "}}, ValidationError)
        self.assertRejected(self.users.update_user, {"id": uid}, ValidationError)
        self.assertRejected(self.users.update_user,
                            {"id": "nope", "user": {"display_name": "x"}}, NotFound)

    def test_persistence_across_restart(self):
        uid = self.make_user()
        self.build()
        self.assertEqual(self.call(self.users.describe_user, {"id": uid})["name"], "alice")
        self.assertRejected(self.users.create_user,
                            {"name": "alice", "display_name": "x"}, ValidationError)