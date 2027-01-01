from django.db import migrations

TITLE_MAP = {
    "faction leader": "Faction Leader",
    "presiding magistrate": "Presiding Magistrate",
    "prior consul": "Prior Consul",
    "proconsul": "Proconsul",
}

STATUS_ITEM_MAP = {
    "suggested dictator": "suggested Dictator",
    "incoming censor": "incoming Censor",
    "incoming consul": "incoming Consul",
    "free tribune": "free Tribune",
    "returned governor": "returned Governor",
    "swayed legions": "swayed Legions",
}

PROFITEERED = "profiteered from "


def remap(apps, title_map, status_map, concession_case):
    Senator = apps.get_model("rorapp", "Senator")
    for senator in Senator.objects.all():
        titles = [title_map.get(t, t) for t in senator.titles]
        status_items = [
            PROFITEERED + concession_case(s[len(PROFITEERED):])
            if s.startswith(PROFITEERED)
            else status_map.get(s, s)
            for s in senator.status_items
        ]
        if titles != senator.titles or status_items != senator.status_items:
            senator.titles = titles
            senator.status_items = status_items
            senator.save(update_fields=["titles", "status_items"])


def forwards(apps, schema_editor):
    remap(apps, TITLE_MAP, STATUS_ITEM_MAP, str.title)


def backwards(apps, schema_editor):
    concessions = [
        "armaments", "ship building", "Aegyptian grain", "Sicilian grain",
        "harbor fees", "mining", "Latium tax farmer", "Etruria tax farmer",
        "Samnium tax farmer", "Campania tax farmer", "Apulia tax farmer",
        "Lucania tax farmer", "land commissioner",
    ]
    untitle = {c.title(): c for c in concessions}
    remap(
        apps,
        {v: k for k, v in TITLE_MAP.items()},
        {v: k for k, v in STATUS_ITEM_MAP.items()},
        lambda c: untitle.get(c, c),
    )


class Migration(migrations.Migration):

    dependencies = [
        ("rorapp", "0084_interrupted_motion"),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
