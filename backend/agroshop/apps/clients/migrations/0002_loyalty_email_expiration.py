from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('clients', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='client',
            name='accepte_email',
            field=models.BooleanField(default=True, help_text='Accepte les e-mails marketing et transactionnels'),
        ),
        migrations.AddField(
            model_name='transactionfidelite',
            name='date_expiration',
            field=models.DateTimeField(blank=True, help_text='Date d’expiration des points pour les transactions positives', null=True),
        ),
    ]
