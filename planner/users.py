import json

from user_base import UserBase

from . import validators as v
from .errors import ValidationError


class UserService(UserBase):
    def __init__(self, store):
        self.store = store

    def create_user(self, request: str) -> str:
        data = v.parse(request)
        name = v.text(data, "name", 64)
        display_name = v.text(data, "display_name", 64)
        users = self.store["users"]
        v.ensure_unique(users, "user name must be unique", name=name)
        user_id = v.new_id()
        users[user_id] = {
            "name": name,
            "display_name": display_name,
            "creation_time": v.now(),
        }
        self.store.save("users", user_id)
        return json.dumps({"id": user_id})

    def list_users(self) -> str:
        return json.dumps([
            {"id": uid, "name": u["name"], "display_name": u["display_name"],
             "creation_time": u["creation_time"]}
            for uid, u in self.store["users"].items()
        ])

    def describe_user(self, request: str) -> str:
        data = v.parse(request)
        user = v.get(self.store["users"], data.get("id"), "User")
        return json.dumps({
            "name": user["name"],
            "description": user["display_name"],
            "display_name": user["display_name"],
            "creation_time": user["creation_time"],
        })

    def update_user(self, request: str) -> str:
        data = v.parse(request)
        user_id = data.get("id")
        user = v.get(self.store["users"], user_id, "User")
        changes = data.get("user")
        if not isinstance(changes, dict):
            raise ValidationError("'user' must be an object")
        name = v.text(changes, "name", 64, required=False)
        if name is not None and name != user["name"]:
            raise ValidationError("user name cannot be updated")
        display_name = v.text(changes, "display_name", 128, required=False)
        if display_name is not None:
            user["display_name"] = display_name
            self.store.save("users", user_id)
        return json.dumps({})

    def get_user_teams(self, request: str) -> str:
        data = v.parse(request)
        user_id = data.get("id")
        v.get(self.store["users"], user_id, "User")
        return json.dumps([
            {"id": tid, "name": t["name"], "description": t["description"],
             "creation_time": t["creation_time"]}
            for tid, t in self.store["teams"].items()
            if user_id in t["members"]
        ])