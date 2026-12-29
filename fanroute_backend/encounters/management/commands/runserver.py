import logging
import os
from threading import Thread

from django.conf import settings
from django.contrib.staticfiles.management.commands.runserver import Command as StaticfilesCommand
from django.core.management import call_command
from django.db import connections

logger = logging.getLogger(__name__)


def update_fan_trips():
    try:
        call_command("update_fan_trips")
    except Exception:
        logger.exception("Could not update Fan group Trips on server startup")
    finally:
        connections.close_all()


class Command(StaticfilesCommand):
    def run(self, **options):
        if settings.FAN_TRIPS_UPDATE_ON_START and (
            not options["use_reloader"] or os.environ.get("RUN_MAIN") != "true"
        ):
            Thread(target=update_fan_trips, daemon=True).start()
        super().run(**options)
