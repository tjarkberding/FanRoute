from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("encounters", "0002_delete_awaytrip"),
    ]

    operations = [
        migrations.DeleteModel(
            name="EncounterLeg",
        ),
        migrations.DeleteModel(
            name="Encounter",
        ),
    ]
