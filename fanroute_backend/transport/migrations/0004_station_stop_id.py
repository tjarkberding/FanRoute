from django.db import migrations, models


def clear_transport_cache(apps, schema_editor):
    database = schema_editor.connection.alias
    for model in ("Journey", "Station"):
        apps.get_model("transport", model).objects.using(database).all().delete()


class Migration(migrations.Migration):
    dependencies = [
        ("transport", "0003_auto_20260325_1127"),
        ("encounters", "0002_delete_awaytrip"),
    ]

    operations = [
        migrations.RunPython(clear_transport_cache, migrations.RunPython.noop),
        migrations.RenameField(model_name="station", old_name="ibnr", new_name="stop_id"),
        migrations.AlterField(
            model_name="station",
            name="stop_id",
            field=models.CharField(max_length=255, unique=True),
        ),
        migrations.CreateModel(
            name="JourneySearch",
            fields=[
                ("id", models.BigAutoField(
                    auto_created=True, primary_key=True, serialize=False, verbose_name="ID",
                )),
                ("search_origin_id", models.CharField(max_length=255)),
                ("search_destination_id", models.CharField(max_length=255)),
                ("mode", models.CharField(
                    choices=[("arrival", "Arrival"), ("departure", "Departure")], max_length=10,
                )),
                ("earliest_time", models.DateTimeField()),
                ("latest_time", models.DateTimeField()),
                ("max_results", models.PositiveIntegerField()),
                ("journeys", models.ManyToManyField(
                    related_name="searches", to="transport.journey",
                )),
            ],
            options={
                "constraints": [models.UniqueConstraint(
                    fields=(
                        "search_origin_id", "search_destination_id", "mode",
                        "earliest_time", "latest_time", "max_results",
                    ),
                    name="unique_journey_search",
                )],
            },
        ),
    ]
