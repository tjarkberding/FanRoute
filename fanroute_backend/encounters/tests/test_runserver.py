import os
import subprocess
import sys
from threading import Event, current_thread
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase, override_settings


@override_settings(FAN_TRIPS_UPDATE_ON_START=True)
class RunserverRefreshTests(SimpleTestCase):
    def test_server_start_updates_fan_trips(self):
        updated = Event()
        with (
            patch.dict(os.environ, {"RUN_MAIN": "false"}),
            patch("django.contrib.staticfiles.management.commands.runserver.Command.run"),
            patch(
                "encounters.management.commands.update_fan_trips.Command.handle",
                side_effect=lambda *args, **kwargs: updated.set(),
            ) as update,
        ):
            call_command("runserver")
            self.assertTrue(updated.wait(2))
        update.assert_called_once()

    def test_noreload_updates_fan_trips(self):
        updated = Event()
        with (
            patch.dict(os.environ, {"RUN_MAIN": "false"}),
            patch("django.contrib.staticfiles.management.commands.runserver.Command.run"),
            patch(
                "encounters.management.commands.update_fan_trips.Command.handle",
                side_effect=lambda *args, **kwargs: updated.set(),
            ) as update,
        ):
            call_command("runserver", use_reloader=False)
            self.assertTrue(updated.wait(2))
        update.assert_called_once()

    def test_reloader_children_do_not_update_again(self):
        with (
            patch.dict(os.environ, {"RUN_MAIN": "true"}),
            patch("django.contrib.staticfiles.management.commands.runserver.Command.run"),
            patch("encounters.management.commands.update_fan_trips.Command.handle") as update,
        ):
            call_command("runserver")
            call_command("runserver")
        update.assert_not_called()

    @override_settings(FAN_TRIPS_UPDATE_ON_START=False)
    def test_refresh_can_be_disabled(self):
        with (
            patch.dict(os.environ, {"RUN_MAIN": "false"}),
            patch("django.contrib.staticfiles.management.commands.runserver.Command.run"),
            patch("encounters.management.commands.update_fan_trips.Command.handle") as update,
        ):
            call_command("runserver", use_reloader=False)
            call_command("runserver")
        update.assert_not_called()

    def test_environment_variable_controls_setting(self):
        for value, expected in (("false", "False"), ("true", "True")):
            with self.subTest(value=value):
                result = subprocess.run(
                    [sys.executable, "-c", "from core.settings import FAN_TRIPS_UPDATE_ON_START; "
                     "print(FAN_TRIPS_UPDATE_ON_START)"],
                    env={**os.environ, "FAN_TRIPS_UPDATE_ON_START": value},
                    capture_output=True,
                    text=True,
                    check=True,
                )
                self.assertEqual(result.stdout.strip(), expected)

    def test_other_commands_do_not_update(self):
        with (
            patch("encounters.management.commands.update_fan_trips.Command.handle") as update,
            patch("django.core.management.commands.migrate.Command.handle", return_value=None),
            patch(
                "django.core.management.commands.makemigrations.Command.handle", return_value=None
            ),
        ):
            call_command("check")
            call_command("migrate")
            call_command("makemigrations")
        update.assert_not_called()

    def test_server_runs_while_refresh_is_blocked_in_daemon_thread(self):
        started = Event()
        release = Event()
        finished = Event()
        daemon = []

        def blocked_update(*args, **kwargs):
            daemon.append(current_thread().daemon)
            started.set()
            try:
                release.wait(5)
            finally:
                finished.set()

        try:
            with (
                patch.dict(os.environ, {"RUN_MAIN": "false"}),
                patch(
                    "django.contrib.staticfiles.management.commands.runserver.Command.run",
                    side_effect=lambda **kwargs: self.assertTrue(started.wait(2)),
                ) as server,
                patch(
                    "encounters.management.commands.update_fan_trips.Command.handle",
                    side_effect=blocked_update,
                ),
            ):
                call_command("runserver", use_reloader=False)
                server.assert_called_once()
                self.assertFalse(finished.is_set())
                self.assertEqual(daemon, [True])
        finally:
            release.set()
            self.assertTrue(finished.wait(2))

    def test_refresh_failure_is_logged_without_stopping_server(self):
        logged = Event()
        with (
            patch.dict(os.environ, {"RUN_MAIN": "false"}),
            patch("django.contrib.staticfiles.management.commands.runserver.Command.run") as server,
            patch(
                "encounters.management.commands.update_fan_trips.Command.handle",
                side_effect=RuntimeError("database unavailable"),
            ),
            patch(
                "encounters.management.commands.runserver.logger.exception",
                side_effect=lambda *args, **kwargs: logged.set(),
            ) as log,
        ):
            call_command("runserver", use_reloader=False)
            self.assertTrue(logged.wait(2))
        server.assert_called_once()
        log.assert_called_once()
