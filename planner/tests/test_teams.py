from planner.errors import NotFound, ValidationError

from .base import PlannerTestCase


class TeamTests(PlannerTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.make_user("admin", "Admin")

    def test_create_and_describe(self):
        tid = self.make_team(self.admin)
        info = self.call(self.teams.describe_team, {"id": tid})
        self.assertEqual(info["name"], "team1")
        self.assertEqual(info["admin"], self.admin)
        self.assertIn("creation_time", info)

    def test_create_validation(self):
        self.make_team(self.admin)
        bad = [
            {"name": "team1", "description": "d", "admin": self.admin},  # duplicate
            {"name": "x" * 65, "description": "d", "admin": self.admin},
            {"name": "t2", "description": "x" * 129, "admin": self.admin},
            {"name": "", "description": "d", "admin": self.admin},
            {"description": "d", "admin": self.admin},
        ]
        for payload in bad:
            self.assertRejected(self.teams.create_team, payload, ValidationError)
        self.assertRejected(self.teams.create_team,
                            {"name": "t2", "description": "d", "admin": "ghost"}, NotFound)
        self.assertRejected(self.teams.create_team,
                            {"name": "t2", "description": "d"}, ValidationError)

    def test_list_teams(self):
        self.assertEqual(self.call(self.teams.list_teams), [])
        self.make_team(self.admin, "a")
        self.make_team(self.admin, "b")
        teams = self.call(self.teams.list_teams)
        self.assertEqual([t["name"] for t in teams], ["a", "b"])
        self.assertEqual(teams[0]["admin"], self.admin)

    def test_describe_missing(self):
        self.assertRejected(self.teams.describe_team, {"id": "nope"}, NotFound)

    def test_update_team(self):
        tid = self.make_team(self.admin)
        self.make_team(self.admin, "other")
        other = self.make_user("bob", "Bob")
        self.call(self.teams.update_team, {"id": tid, "team": {
            "name": "renamed", "description": "new", "admin": other}})
        info = self.call(self.teams.describe_team, {"id": tid})
        self.assertEqual((info["name"], info["description"], info["admin"]),
                         ("renamed", "new", other))
        members = [u["id"] for u in self.call(self.teams.list_team_users, {"id": tid})]
        self.assertIn(other, members)  # new admin becomes a member

    def test_update_validation(self):
        tid = self.make_team(self.admin)
        self.make_team(self.admin, "other")
        self.assertRejected(self.teams.update_team,
                            {"id": tid, "team": {"name": "other"}}, ValidationError)
        self.assertRejected(self.teams.update_team,
                            {"id": tid, "team": {"name": "x" * 65}}, ValidationError)
        self.assertRejected(self.teams.update_team,
                            {"id": tid, "team": {"description": "x" * 129}}, ValidationError)
        self.assertRejected(self.teams.update_team,
                            {"id": tid, "team": {"admin": "ghost"}}, NotFound)
        self.assertRejected(self.teams.update_team, {"id": "nope", "team": {}}, NotFound)
        # failed update must not change anything
        self.assertEqual(self.call(self.teams.describe_team, {"id": tid})["name"], "team1")
        # keeping the same name is allowed
        self.call(self.teams.update_team, {"id": tid, "team": {"name": "team1"}})

    def test_add_and_list_users(self):
        tid = self.make_team(self.admin)
        u1, u2 = self.make_user("u1", "U1"), self.make_user("u2", "U2")
        self.call(self.teams.add_users_to_team, {"id": tid, "users": [u1, u2, u1]})
        self.call(self.teams.add_users_to_team, {"id": tid, "users": [u1]})  # no duplicate
        users = self.call(self.teams.list_team_users, {"id": tid})
        self.assertEqual([u["id"] for u in users], [self.admin, u1, u2])
        self.assertEqual(users[1]["name"], "u1")

    def test_add_validation(self):
        tid = self.make_team(self.admin)
        self.assertRejected(self.teams.add_users_to_team,
                            {"id": tid, "users": ["ghost"]}, NotFound)
        self.assertRejected(self.teams.add_users_to_team,
                            {"id": tid, "users": []}, ValidationError)
        self.assertRejected(self.teams.add_users_to_team, {"id": tid}, ValidationError)
        self.assertRejected(self.teams.add_users_to_team,
                            {"id": "nope", "users": [self.admin]}, NotFound)

    def test_add_is_all_or_nothing(self):
        tid = self.make_team(self.admin)
        u1 = self.make_user("u1", "U1")
        self.assertRejected(self.teams.add_users_to_team,
                            {"id": tid, "users": [u1, "ghost"]}, NotFound)
        self.assertEqual(len(self.call(self.teams.list_team_users, {"id": tid})), 1)

    def test_team_size_cap(self):
        tid = self.make_team(self.admin)
        ids = [self.make_user(f"u{i}", "U") for i in range(50)]
        self.assertRejected(self.teams.add_users_to_team,
                            {"id": tid, "users": ids + [self.admin]}, ValidationError)
        self.call(self.teams.add_users_to_team, {"id": tid, "users": ids[:49]})  # 50 total
        self.assertRejected(self.teams.add_users_to_team,
                            {"id": tid, "users": [ids[49]]}, ValidationError)
        self.assertEqual(len(self.call(self.teams.list_team_users, {"id": tid})), 50)

    def test_remove_users(self):
        tid = self.make_team(self.admin)
        u1, u2 = self.make_user("u1", "U1"), self.make_user("u2", "U2")
        self.call(self.teams.add_users_to_team, {"id": tid, "users": [u1, u2]})
        self.call(self.teams.remove_users_from_team, {"id": tid, "users": [u1]})
        users = [u["id"] for u in self.call(self.teams.list_team_users, {"id": tid})]
        self.assertEqual(users, [self.admin, u2])

    def test_remove_validation(self):
        tid = self.make_team(self.admin)
        u1 = self.make_user("u1", "U1")
        self.assertRejected(self.teams.remove_users_from_team,
                            {"id": tid, "users": [u1]}, ValidationError)  # not a member
        self.assertRejected(self.teams.remove_users_from_team,
                            {"id": tid, "users": [self.admin]}, ValidationError)  # admin
        self.assertRejected(self.teams.remove_users_from_team,
                            {"id": tid, "users": []}, ValidationError)
        self.assertRejected(self.teams.remove_users_from_team,
                            {"id": "nope", "users": [u1]}, NotFound)

    def test_get_user_teams(self):
        t1 = self.make_team(self.admin, "t1")
        self.make_team(self.make_user("bob", "Bob"), "t2")
        teams = self.call(self.users.get_user_teams, {"id": self.admin})
        self.assertEqual([t["id"] for t in teams], [t1])
        self.assertRejected(self.users.get_user_teams, {"id": "nope"}, NotFound)

    def test_persistence_across_restart(self):
        tid = self.make_team(self.admin)
        u1 = self.make_user("u1", "U1")
        self.call(self.teams.add_users_to_team, {"id": tid, "users": [u1]})
        self.build()
        users = [u["id"] for u in self.call(self.teams.list_team_users, {"id": tid})]
        self.assertEqual(users, [self.admin, u1])
