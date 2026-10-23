import json
import shutil
import tempfile
from pathlib import Path

from django.test import SimpleTestCase

from planner.boards import BoardService
from planner.errors import ApiError
from planner.storage import Store
from planner.teams import TeamService
from planner.users import UserService


class PlannerTestCase(SimpleTestCase):
    """Builds fresh services on a temporary db/out directory for every test."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, ignore_errors=True)
        self.build()

    def build(self):
        """(Re)create the services; calling it again simulates a restart."""
        self.store = Store(self.tmp / "db")
        self.out_dir = self.tmp / "out"
        self.users = UserService(self.store)
        self.teams = TeamService(self.store)
        self.boards = BoardService(self.store, self.out_dir)

    @staticmethod
    def call(method, payload=None):
        """Call an API method with a dict and return the decoded JSON result."""
        result = method(json.dumps(payload)) if payload is not None else method()
        return json.loads(result)

    def make_user(self, name="alice", display_name="Alice"):
        return self.call(self.users.create_user,
                         {"name": name, "display_name": display_name})["id"]

    def make_team(self, admin, name="team1", description="a team"):
        return self.call(self.teams.create_team,
                         {"name": name, "description": description, "admin": admin})["id"]

    def make_board(self, team_id, name="board1", description="a board"):
        return self.call(self.boards.create_board,
                         {"name": name, "description": description,
                          "team_id": team_id})["id"]

    def make_task(self, board_id, user_id, title="task1", description="do it"):
        return self.call(self.boards.add_task,
                         {"board_id": board_id, "title": title,
                          "description": description, "user_id": user_id})["id"]

    def assertRejected(self, method, payload=None, error=ApiError):
        with self.assertRaises(error):
            method(json.dumps(payload)) if payload is not None else method()
