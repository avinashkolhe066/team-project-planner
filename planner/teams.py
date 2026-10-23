import json

from team_base import TeamBase

from . import validators as v
from .errors import ValidationError

MAX_USERS = 50


class TeamService(TeamBase):
    def __init__(self, store):
        self.store = store

    def _check_unique_name(self, name, own_id=None):
        v.ensure_unique(self.store["teams"], "team name must be unique", own_id, name=name)

    def _check_admin(self, admin_id):
        v.get(self.store["users"], admin_id, "Admin user")

    def create_team(self, request: str) -> str:
        data = v.parse(request)
        name = v.text(data, "name", 64)
        description = v.description(data)
        admin = data.get("admin")
        self._check_admin(admin)
        self._check_unique_name(name)
        team_id = v.new_id()
        self.store["teams"][team_id] = {
            "name": name,
            "description": description,
            "creation_time": v.now(),
            "admin": admin,
            "members": [admin],  # the admin is always a member
        }
        self.store.save("teams", team_id)
        return json.dumps({"id": team_id})

    def list_teams(self) -> str:
        return json.dumps([
            {"id": tid, "name": t["name"], "description": t["description"],
             "creation_time": t["creation_time"], "admin": t["admin"]}
            for tid, t in self.store["teams"].items()
        ])

    def describe_team(self, request: str) -> str:
        data = v.parse(request)
        team = v.get(self.store["teams"], data.get("id"), "Team")
        return json.dumps({
            "name": team["name"], "description": team["description"],
            "creation_time": team["creation_time"], "admin": team["admin"],
        })

    def update_team(self, request: str) -> str:
        data = v.parse(request)
        team_id = data.get("id")
        team = v.get(self.store["teams"], team_id, "Team")
        changes = data.get("team")
        if not isinstance(changes, dict):
            raise ValidationError("'team' must be an object")
        name = v.text(changes, "name", 64, required=False)
        description = v.description(changes, default=None)
        admin = changes.get("admin")
        if name is not None:
            self._check_unique_name(name, team_id)
        if admin is not None:
            self._check_admin(admin)
            if admin not in team["members"] and len(team["members"]) >= MAX_USERS:
                raise ValidationError(f"a team can have at most {MAX_USERS} users")
        # all checks passed, now apply
        if name is not None:
            team["name"] = name
        if description is not None:
            team["description"] = description
        if admin is not None:
            team["admin"] = admin
            if admin not in team["members"]:
                team["members"].append(admin)
        self.store.save("teams", team_id)
        return json.dumps({})

    def add_users_to_team(self, request: str):
        data = v.parse(request)
        team_id = data.get("id")
        team = v.get(self.store["teams"], team_id, "Team")
        user_ids = v.user_list(data, "users", MAX_USERS)
        for user_id in user_ids:
            v.get(self.store["users"], user_id, "User")
        new_members = [u for u in user_ids if u not in team["members"]]
        if len(team["members"]) + len(new_members) > MAX_USERS:
            raise ValidationError(f"a team can have at most {MAX_USERS} users")
        team["members"].extend(new_members)
        self.store.save("teams", team_id)
        return json.dumps({})

    def remove_users_from_team(self, request: str):
        data = v.parse(request)
        team_id = data.get("id")
        team = v.get(self.store["teams"], team_id, "Team")
        user_ids = v.user_list(data, "users", MAX_USERS)
        for user_id in user_ids:
            if user_id not in team["members"]:
                raise ValidationError(f"user {user_id} is not in the team")
        if team["admin"] in user_ids:
            raise ValidationError("the team admin cannot be removed")
        team["members"] = [u for u in team["members"] if u not in user_ids]
        self.store.save("teams", team_id)
        return json.dumps({})

    def list_team_users(self, request: str):
        data = v.parse(request)
        team = v.get(self.store["teams"], data.get("id"), "Team")
        users = self.store["users"]
        return json.dumps([
            {"id": uid, "name": users[uid]["name"],
             "display_name": users[uid]["display_name"]}
            for uid in team["members"]
        ])