import json
import shutil
import tempfile
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase

from planner import views
from planner.boards import BoardService
from planner.storage import Store
from planner.teams import TeamService
from planner.users import UserService


class HttpApiTests(SimpleTestCase):
    """End-to-end checks through the Django URLs, using a temporary db/out folder."""

    def setUp(self):
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        store = Store(tmp / "db")
        services = {"users": UserService(store), "teams": TeamService(store),
                    "boards": BoardService(store, tmp / "out")}
        for patcher in (patch.object(views, "store", store),
                        patch.dict(views.SERVICES, services)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def post(self, route, payload=None):
        body = json.dumps(payload) if payload is not None else ""
        return self.client.post(f"/api/{route}", body, content_type="application/json")

    def test_full_flow(self):
        uid = self.post("users/create", {"name": "a", "display_name": "A"}).json()["id"]
        tid = self.post("teams/create",
                        {"name": "t", "description": "d", "admin": uid}).json()["id"]
        bid = self.post("boards/create",
                        {"name": "b", "description": "d", "team_id": tid}).json()["id"]
        task = self.post("tasks/add", {"board_id": bid, "title": "x", "description": "d",
                                       "user_id": uid}).json()["id"]
        self.assertEqual(self.post("users/list").json()[0]["name"], "a")
        self.assertEqual(self.post("boards/close", {"id": bid}).status_code, 400)
        self.post("tasks/update-status", {"id": task, "status": "COMPLETE"})
        self.assertEqual(self.post("boards/close", {"id": bid}).status_code, 200)
        self.assertIn("out_file", self.post("boards/export", {"id": bid}).json())

    def test_error_codes(self):
        self.assertEqual(self.post("users/describe", {"id": "ghost"}).status_code, 404)
        self.assertEqual(self.post("users/create", {"name": "a"}).status_code, 400)
        response = self.client.post("/api/users/create", "not json",
                                    content_type="application/json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.json())
        self.assertEqual(self.client.get("/api/users/list").status_code, 405)