import json
from pathlib import Path

from project_board_base import ProjectBoardBase

from . import validators as v
from .errors import ValidationError
from .export import STATUSES, render_board


class BoardService(ProjectBoardBase):
    def __init__(self, store, out_dir):
        self.store = store
        self.out_dir = Path(out_dir)

    def _open_board(self, board_id):
        board = v.get(self.store["boards"], board_id, "Board")
        if board["status"] != "OPEN":
            raise ValidationError("board is closed")
        return board

    def _board_tasks(self, board):
        return [self.store["tasks"][tid] for tid in board["task_ids"]]

    def create_board(self, request: str):
        data = v.parse(request)
        name = v.text(data, "name", 64)
        description = v.description(data)
        team_id = data.get("team_id")
        v.get(self.store["teams"], team_id, "Team")
        v.ensure_unique(self.store["boards"], "board name must be unique for a team",
                        team_id=team_id, name=name)
        board_id = v.new_id()
        self.store["boards"][board_id] = {
            "name": name,
            "description": description,
            "team_id": team_id,
            "status": "OPEN",
            "creation_time": v.now(),
            "end_time": None,
            "task_ids": [],
        }
        self.store.save("boards", board_id)
        return json.dumps({"id": board_id})

    def close_board(self, request: str) -> str:
        data = v.parse(request)
        board_id = data.get("id")
        board = self._open_board(board_id)
        if any(t["status"] != "COMPLETE" for t in self._board_tasks(board)):
            raise ValidationError("all tasks must be COMPLETE to close the board")
        board["status"] = "CLOSED"
        board["end_time"] = v.now()
        self.store.save("boards", board_id)
        return json.dumps({})

    def add_task(self, request: str) -> str:
        data = v.parse(request)
        board_id = data.get("board_id")
        board = self._open_board(board_id)
        title = v.text(data, "title", 64)
        description = v.description(data)
        user_id = data.get("user_id")
        v.get(self.store["users"], user_id, "User")
        if user_id not in self.store["teams"][board["team_id"]]["members"]:
            raise ValidationError("user is not a member of the board's team")
        if any(t["title"] == title for t in self._board_tasks(board)):
            raise ValidationError("task title must be unique for a board")
        task_id = v.new_id()
        self.store["tasks"][task_id] = {
            "board_id": board_id,
            "title": title,
            "description": description,
            "user_id": user_id,
            "status": "OPEN",
            "creation_time": v.now(),
        }
        board["task_ids"].append(task_id)
        self.store.save("tasks", task_id)
        self.store.save("boards", board_id)
        return json.dumps({"id": task_id})

    def update_task_status(self, request: str):
        data = v.parse(request)
        task_id = data.get("id")
        task = v.get(self.store["tasks"], task_id, "Task")
        status = data.get("status")
        if status not in STATUSES:
            raise ValidationError(f"status must be one of {', '.join(STATUSES)}")
        self._open_board(task["board_id"])
        task["status"] = status
        self.store.save("tasks", task_id)
        return json.dumps({})

    def list_boards(self, request: str) -> str:
        data = v.parse(request)
        team_id = data.get("id")
        v.get(self.store["teams"], team_id, "Team")
        return json.dumps([
            {"id": bid, "name": b["name"]}
            for bid, b in self.store["boards"].items()
            if b["team_id"] == team_id and b["status"] == "OPEN"
        ])

    def export_board(self, request: str) -> str:
        data = v.parse(request)
        board_id = data.get("id")
        board = v.get(self.store["boards"], board_id, "Board")
        team = self.store["teams"][board["team_id"]]
        user_names = {uid: u["display_name"] for uid, u in self.store["users"].items()}
        text = render_board(board, team["name"], self._board_tasks(board), user_names)
        self.out_dir.mkdir(parents=True, exist_ok=True)
        file_name = f"board_{board_id}.txt"
        (self.out_dir / file_name).write_text(text, encoding="utf-8")
        return json.dumps({"out_file": file_name})