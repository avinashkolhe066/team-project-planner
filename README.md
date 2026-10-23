# Team Project Planner

Django implementation of the user, team, board and task APIs defined in
`user_base.py`, `team_base.py` and `project_board_base.py`.

## Setup

```bash
pip install -r requirements.txt
python manage.py test            # run the tests
python manage.py runserver       # start at http://127.0.0.1:8000
```

## Using the API

Every method is a `POST` endpoint under `/api/`. The body is the JSON string from the
method docstring and the response is the JSON it describes. Errors return
`{"error": "..."}` with status 400 (invalid input) or 404 (resource not found).

| Endpoint | Method |
|---|---|
| `users/create`, `users/list`, `users/describe`, `users/update`, `users/teams` | `create_user`, `list_users`, `describe_user`, `update_user`, `get_user_teams` |
| `teams/create`, `teams/list`, `teams/describe`, `teams/update` | `create_team`, `list_teams`, `describe_team`, `update_team` |
| `teams/add-users`, `teams/remove-users`, `teams/users` | `add_users_to_team`, `remove_users_from_team`, `list_team_users` |
| `boards/create`, `boards/close`, `boards/list`, `boards/export` | `create_board`, `close_board`, `list_boards`, `export_board` |
| `tasks/add`, `tasks/update-status` | `add_task`, `update_task_status` |

Example: `curl -X POST localhost:8000/api/users/create -d '{"name":"avi","display_name":"Avi"}'`

## Architecture

```
planner/
  users.py, teams.py, boards.py   concrete classes extending the base classes
  storage.py                      JSON file store (db/)
  validators.py, errors.py        shared input checks and exceptions
  export.py                       text view used by export_board
  views.py, urls.py               thin HTTP layer: one route per method
```

- **Persistence:** one append-only JSON-lines file per collection (`db/users.jsonl`,
  `teams.jsonl`, `boards.jsonl`, `tasks.jsonl`). Data is kept in memory for fast reads; a
  change appends one line, so write cost does not grow with data size. On startup lines are
  replayed (last line per id wins) and the file is compacted atomically (temp file + rename)
  if it has stale or half-written lines. No SQL database is used, so there are no Django
  models or migrations.
- **Services:** each base class has one service class. They raise `ValidationError` /
  `NotFound`, and the view turns these into 400 / 404.
- **Concurrency:** requests run one at a time under a lock, which keeps the files
  consistent. The store is meant for a single server process.
- **Tests:** `planner/tests/` uses a temporary directory, so real `db/` is never touched.
  Restart persistence is tested by building the services again on the same files.

## Assumptions

The base classes leave these open, so I chose:

1. `add_task` needs a `board_id` (the docstring has none, but a task must belong to a board).
2. The server sets all `creation_time` values; a client-sent value is ignored.
3. Display name is max 64 characters on create and 128 on update, as the docstrings say.
4. `update_user` rejects a different `name`; sending the same name is fine.
5. `describe_user` also returns `display_name`, with `description` holding the same value.
6. List responses also include `id` so callers can use the other APIs.
7. The team admin must be an existing user and is always a team member. The admin cannot
   be removed; a new admin from `update_team` is added to the team.
8. A team has at most 50 members in total. Add and remove requests accept at most 50 ids.
   Adding existing members is ignored; removing a non-member is an error. Requests are
   all-or-nothing.
9. A task's user must be a member of the board's team.
10. Task statuses: new tasks start `OPEN`; any change between `OPEN`, `IN_PROGRESS` and
    `COMPLETE` is allowed.
11. `close_board` needs every task `COMPLETE` (a board with no tasks can be closed). It
    sets `CLOSED` and `end_time`. Closed boards accept no new tasks or status changes.
12. `list_boards` returns only `OPEN` boards of the team.
13. `export_board` writes `out/board_<id>.txt` with board info, a progress bar and tasks
    grouped by status; the response is the file name.
14. Names and titles are trimmed and must not be empty. Uniqueness is case-sensitive.