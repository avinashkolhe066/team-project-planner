from planner.errors import NotFound, ValidationError

from .base import PlannerTestCase


class BoardTests(PlannerTestCase):
    def setUp(self):
        super().setUp()
        self.admin = self.make_user("admin", "Admin")
        self.team = self.make_team(self.admin)

    def status_of(self, board_id):
        return self.store["boards"][board_id]["status"]

    # ---- boards
    def test_create_and_list_boards(self):
        bid = self.make_board(self.team)
        boards = self.call(self.boards.list_boards, {"id": self.team})
        self.assertEqual(boards, [{"id": bid, "name": "board1"}])
        self.assertEqual(self.store["boards"][bid]["status"], "OPEN")

    def test_create_board_validation(self):
        self.make_board(self.team)
        bad = [
            {"name": "board1", "description": "d", "team_id": self.team},  # duplicate
            {"name": "x" * 65, "description": "d", "team_id": self.team},
            {"name": "b2", "description": "x" * 129, "team_id": self.team},
            {"description": "d", "team_id": self.team},
        ]
        for payload in bad:
            self.assertRejected(self.boards.create_board, payload, ValidationError)
        self.assertRejected(self.boards.create_board,
                            {"name": "b2", "description": "d", "team_id": "ghost"}, NotFound)

    def test_same_board_name_in_different_teams(self):
        other = self.make_team(self.make_user("bob", "Bob"), "team2")
        self.make_board(self.team, "shared")
        self.make_board(other, "shared")

    def test_list_boards_only_open_and_per_team(self):
        other = self.make_team(self.make_user("bob", "Bob"), "team2")
        open_board = self.make_board(self.team, "open")
        closed = self.make_board(self.team, "closed")
        self.make_board(other, "elsewhere")
        self.call(self.boards.close_board, {"id": closed})
        boards = self.call(self.boards.list_boards, {"id": self.team})
        self.assertEqual([b["id"] for b in boards], [open_board])
        self.assertRejected(self.boards.list_boards, {"id": "ghost"}, NotFound)

    # ---- tasks
    def test_add_task(self):
        bid = self.make_board(self.team)
        tid = self.make_task(bid, self.admin)
        self.assertEqual(self.store["tasks"][tid]["status"], "OPEN")

    def test_add_task_validation(self):
        bid = self.make_board(self.team)
        outsider = self.make_user("out", "Out")
        self.make_task(bid, self.admin)
        base = {"board_id": bid, "description": "d", "user_id": self.admin}
        for extra in ({"title": "task1"},          # duplicate title
                      {"title": "x" * 65},
                      {"title": "t", "description": "x" * 129},
                      {"title": ""},
                      {"title": "t", "user_id": outsider}):  # not in team
            self.assertRejected(self.boards.add_task, {**base, **extra}, ValidationError)
        self.assertRejected(self.boards.add_task, {**base, "title": "t", "user_id": "ghost"},
                            NotFound)
        self.assertRejected(self.boards.add_task, {**base, "title": "t", "board_id": "ghost"},
                            NotFound)
        self.assertRejected(self.boards.add_task,
                            {"title": "t", "user_id": self.admin}, ValidationError)

    def test_same_title_on_different_boards(self):
        self.make_task(self.make_board(self.team, "b1"), self.admin)
        self.make_task(self.make_board(self.team, "b2"), self.admin)

    def test_add_task_to_closed_board(self):
        bid = self.make_board(self.team)
        self.call(self.boards.close_board, {"id": bid})
        self.assertRejected(self.boards.add_task,
                            {"board_id": bid, "title": "t", "description": "d",
                             "user_id": self.admin}, ValidationError)

    def test_update_task_status(self):
        tid = self.make_task(self.make_board(self.team), self.admin)
        for status in ("IN_PROGRESS", "COMPLETE", "OPEN"):
            self.call(self.boards.update_task_status, {"id": tid, "status": status})
            self.assertEqual(self.store["tasks"][tid]["status"], status)

    def test_update_task_status_validation(self):
        bid = self.make_board(self.team)
        tid = self.make_task(bid, self.admin)
        self.assertRejected(self.boards.update_task_status,
                            {"id": tid, "status": "DONE"}, ValidationError)
        self.assertRejected(self.boards.update_task_status, {"id": tid}, ValidationError)
        self.assertRejected(self.boards.update_task_status,
                            {"id": "ghost", "status": "OPEN"}, NotFound)
        self.call(self.boards.update_task_status, {"id": tid, "status": "COMPLETE"})
        self.call(self.boards.close_board, {"id": bid})
        self.assertRejected(self.boards.update_task_status,
                            {"id": tid, "status": "OPEN"}, ValidationError)

    # ---- closing
    def test_close_board(self):
        bid = self.make_board(self.team)
        tid = self.make_task(bid, self.admin)
        self.assertRejected(self.boards.close_board, {"id": bid}, ValidationError)
        self.call(self.boards.update_task_status, {"id": tid, "status": "IN_PROGRESS"})
        self.assertRejected(self.boards.close_board, {"id": bid}, ValidationError)
        self.call(self.boards.update_task_status, {"id": tid, "status": "COMPLETE"})
        self.call(self.boards.close_board, {"id": bid})
        board = self.store["boards"][bid]
        self.assertEqual(board["status"], "CLOSED")
        self.assertIsNotNone(board["end_time"])

    def test_close_empty_board_and_errors(self):
        bid = self.make_board(self.team)
        self.call(self.boards.close_board, {"id": bid})
        self.assertRejected(self.boards.close_board, {"id": bid}, ValidationError)  # twice
        self.assertRejected(self.boards.close_board, {"id": "ghost"}, NotFound)

    # ---- export
    def test_export_board(self):
        bid = self.make_board(self.team)
        t1 = self.make_task(bid, self.admin, "write code", "implement it")
        self.make_task(bid, self.admin, "test code")
        self.call(self.boards.update_task_status, {"id": t1, "status": "COMPLETE"})
        result = self.call(self.boards.export_board, {"id": bid})
        text = (self.out_dir / result["out_file"]).read_text(encoding="utf-8")
        self.assertTrue(result["out_file"].endswith(".txt"))
        for expected in ("board1", "team1", "write code", "test code", "Admin",
                         "50%", "COMPLETE (1)", "OPEN (1)", "IN_PROGRESS (0)"):
            self.assertIn(expected, text)

    def test_export_missing_board(self):
        self.assertRejected(self.boards.export_board, {"id": "ghost"}, NotFound)

    # ---- persistence
    def test_persistence_across_restart(self):
        bid = self.make_board(self.team)
        tid = self.make_task(bid, self.admin)
        self.call(self.boards.update_task_status, {"id": tid, "status": "COMPLETE"})
        self.build()
        self.call(self.boards.close_board, {"id": bid})  # sees the COMPLETE task
        self.assertEqual(self.status_of(bid), "CLOSED")
        self.assertRejected(self.boards.create_board,
                            {"name": "board1", "description": "d", "team_id": self.team},
                            ValidationError)
