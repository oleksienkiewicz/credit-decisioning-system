"""Create the analyst group with the permission to review applications."""

from django.db import migrations

ANALYST_GROUP = "Analysts"


def create_analyst_group(apps, schema_editor):
    """Create the group and give it the review permission."""
    Group = apps.get_model("auth", "Group")
    Permission = apps.get_model("auth", "Permission")
    ContentType = apps.get_model("contenttypes", "ContentType")

    content_type, _ = ContentType.objects.get_or_create(
        app_label="applications", model="loanapplication"
    )
    permission, _ = Permission.objects.get_or_create(
        codename="review_application",
        content_type=content_type,
        defaults={"name": "Can review loan applications"},
    )
    group, _ = Group.objects.get_or_create(name=ANALYST_GROUP)
    group.permissions.add(permission)


def delete_analyst_group(apps, schema_editor):
    """Reverse: remove the analyst group."""
    Group = apps.get_model("auth", "Group")
    Group.objects.filter(name=ANALYST_GROUP).delete()


class Migration(migrations.Migration):

    dependencies = [
        ("applications", "0005_applicant_and_analyst"),
        ("auth", "__latest__"),
    ]

    operations = [
        migrations.RunPython(create_analyst_group, delete_analyst_group),
    ]