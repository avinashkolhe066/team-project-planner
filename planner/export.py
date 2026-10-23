STATUSES = ("OPEN", "IN_PROGRESS", "COMPLETE")
_MARKS = {"OPEN": "[ ]", "IN_PROGRESS": "[~]", "COMPLETE": "[x]"}
_WIDTH = 60


def render_board(board, team_name, tasks, user_names):
    """Return a readable text view of a board and its tasks."""
    done = sum(1 for t in tasks if t["status"] == "COMPLETE")
    total = len(tasks)
    percent = round(100 * done / total) if total else 0
    filled = percent * 20 // 100
    lines = [
        "=" * _WIDTH,
        board["name"].center(_WIDTH),
        "=" * _WIDTH,
        f"Team        : {team_name}",
        f"Description : {board['description']}",
        f"Status      : {board['status']}",
        f"Created     : {board['creation_time']}",
    ]
    if board.get("end_time"):
        lines.append(f"Closed      : {board['end_time']}")
    lines.append(f"Progress    : [{'#' * filled}{'.' * (20 - filled)}] "
                 f"{percent}% ({done}/{total} tasks complete)")
    for status in STATUSES:
        group = [t for t in tasks if t["status"] == status]
        lines += ["", f"{status} ({len(group)})", "-" * _WIDTH]
        if not group:
            lines.append("  (none)")
        for task in group:
            lines.append(f"  {_MARKS[status]} {task['title']}")
            lines.append(f"      assigned to: {user_names.get(task['user_id'], 'unknown')}")
            if task["description"]:
                lines.append(f"      {task['description']}")
    return "\n".join(lines) + "\n"
