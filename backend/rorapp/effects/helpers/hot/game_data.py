import json
import os

from django.conf import settings


def load_events() -> dict:
    path = os.path.join(settings.BASE_DIR, "rorapp", "data", "event.json")
    with open(path, "r") as f:
        return json.load(f)
