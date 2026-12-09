from django.db import migrations, models


def clear_transport_cache(apps, schema_editor):
    apps.get_model("transport", "Journey").objects.using(schema_editor.connection.alias).all().delete()
    apps.get_model("transport", "Station").objects.using(schema_editor.connection.alias).all().delete()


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
    ]
