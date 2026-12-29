import logging
import os
import subprocess
import sys
from contextlib import contextmanager
from threading import Event, current_thread
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase, override_settings


@override_settings(FAN_TRIPS_UPDATE_ON_START=True)
class RunserverRefreshTests(SimpleTestCase):
    @contextmanager
    def server_patches(self, run_main="false", **run_options):
        with (
            patch.dict(os.environ, {"RUN_MAIN": run_main}),
            patch(
                "django.contrib.staticfiles.management.commands.runserver.Command.run",
                **run_options,
            ) as server,
        ):
            yield server

    def test_server_start_updates_fan_trips(self):
        for use_reloader in (True, False):
            with self.subTest(use_reloader=use_reloader):
                updated = Event()
                with (
                    self.server_patches(),
                    patch(
                        "encounters.management.commands.update_fan_trips.Command.handle",
                        side_effect=lambda *args, event=updated, **kwargs: event.set(),
                    ) as update,
                ):
                    call_command("runserver", use_reloader=use_reloader)
                    self.assertTrue(updated.wait(2))
                update.assert_called_once()

    def test_reloader_children_do_not_update_again(self):
        with (
            self.server_patches(run_main="true"),
            patch("encounters.management.commands.update_fan_trips.Command.handle") as update,
        ):
            call_command("runserver")
            call_command("runserver")
        update.assert_not_called()

    @override_settings(FAN_TRIPS_UPDATE_ON_START=False)
    def test_refresh_can_be_disabled(self):
        with (
            self.server_patches(),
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
                self.server_patches(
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

        class SignalHandler(logging.Handler):
            def emit(self, record):
                logged.set()

        logger = logging.getLogger("encounters.management.commands.runserver")
        with self.assertLogs(logger, level="ERROR") as captured:
            handler = SignalHandler()
            logger.addHandler(handler)
            try:
                with (
                    self.server_patches() as server,
                    patch(
                        "encounters.management.commands.update_fan_trips.Command.handle",
                        side_effect=RuntimeError("database unavailable"),
                    ),
                ):
                    call_command("runserver", use_reloader=False)
                    self.assertTrue(logged.wait(2))
            finally:
                logger.removeHandler(handler)
        server.assert_called_once()
        self.assertEqual(len(captured.records), 1)
        self.assertIn("Could not update Fan group Trips on server startup", captured.output[0])
        self.assertIsInstance(captured.records[0].exc_info[1], RuntimeError)
        self.assertEqual(str(captured.records[0].exc_info[1]), "database unavailable")
