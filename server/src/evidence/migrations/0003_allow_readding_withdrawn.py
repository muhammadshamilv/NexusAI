from django.db import migrations, models
from django.db.models import Q


class Migration(migrations.Migration):
    dependencies = [("evidence", "0002_video_details")]

    operations = [
        migrations.RemoveConstraint(model_name="evidence", name="evidence_case_hash_unique"),
        migrations.AddConstraint(
            model_name="evidence",
            constraint=models.UniqueConstraint(
                fields=("case", "sha256"), condition=Q(withdrawn_at__isnull=True), name="evidence_case_hash_unique"
            ),
        ),
    ]
