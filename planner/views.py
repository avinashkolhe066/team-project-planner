from django.conf import settings
from django.http import HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .boards import BoardService
from .errors import ApiError
from .storage import Store
from .teams import TeamService
from .users import UserService

store = Store(settings.DB_DIR)
SERVICES = {
    "users": UserService(store),
    "teams": TeamService(store),
    "boards": BoardService(store, settings.OUT_DIR),
}

# URL name -> (service name, method name, takes a request body)
ROUTES = {
    "users/create": ("users", "create_user", True),
    "users/list": ("users", "list_users", False),
    "users/describe": ("users", "describe_user", True),
    "users/update": ("users", "update_user", True),
    "users/teams": ("users", "get_user_teams", True),
    "teams/create": ("teams", "create_team", True),
    "teams/list": ("teams", "list_teams", False),
    "teams/describe": ("teams", "describe_team", True),
    "teams/update": ("teams", "update_team", True),
    "teams/add-users": ("teams", "add_users_to_team", True),
    "teams/remove-users": ("teams", "remove_users_from_team", True),
    "teams/users": ("teams", "list_team_users", True),
    "boards/create": ("boards", "create_board", True),
    "boards/close": ("boards", "close_board", True),
    "boards/list": ("boards", "list_boards", True),
    "boards/export": ("boards", "export_board", True),
    "tasks/add": ("boards", "add_task", True),
    "tasks/update-status": ("boards", "update_task_status", True),
}


@csrf_exempt
@require_POST
def dispatch(request, route):
    """Run one API method. The JSON body is passed to it as-is."""
    service_name, method_name, takes_body = ROUTES[route]
    method = getattr(SERVICES[service_name], method_name)
    try:
        with store.lock:  # one request at a time keeps the files consistent
            result = method(request.body.decode("utf-8")) if takes_body else method()
    except UnicodeDecodeError:
        return JsonResponse({"error": "request body must be UTF-8 JSON"}, status=400)
    except ApiError as error:
        return JsonResponse({"error": str(error)}, status=error.status)
    return HttpResponse(result, content_type="application/json")