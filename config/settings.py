import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret-key")
DEBUG = os.environ.get("DEBUG", "1") == "1"
ALLOWED_HOSTS = ["*"] if DEBUG else ["localhost", "127.0.0.1"]

INSTALLED_APPS = ["planner"]
MIDDLEWARE = []
ROOT_URLCONF = "config.urls"
DATABASES = {}  # no SQL database: data is persisted as JSON files
USE_TZ = True

# Where the application persists its data and exported boards
DB_DIR = BASE_DIR / "db"
OUT_DIR = BASE_DIR / "out"