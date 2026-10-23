from django.urls import path

from .views import ROUTES, dispatch

urlpatterns = [path(route, dispatch, {"route": route}, name=route) for route in ROUTES]
