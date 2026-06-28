"""Add AuditEntry model for business audit logs"""
from django.db import migrations, models
import django.conf


class Migration(migrations.Migration):

    dependencies = [
        ("paiements", "0003_add_payout_transfer_tracking"),
    ]

    operations = [
        migrations.CreateModel(
            name='AuditEntry',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('action', models.CharField(max_length=120)),
                ('object_type', models.CharField(max_length=80, blank=True)),
                ('object_id', models.CharField(max_length=80, blank=True)),
                ('data', models.JSONField(default=dict, blank=True)),
                ('timestamp', models.DateTimeField(auto_now_add=True)),
                ('actor', models.ForeignKey(blank=True, null=True, on_delete=models.SET_NULL, to=django.conf.settings.AUTH_USER_MODEL)),
            ],
            options={
                'ordering': ['-timestamp'],
                'verbose_name': 'Audit Entry',
            },
        ),
    ]
