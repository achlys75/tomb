# Generated manually for TOMB - currency and user settings

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):

    dependencies = [
        ('catalog', '0003_genre_unique_per_parent'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name='media',
            name='currency',
            field=models.CharField(choices=[('EUR', 'Euro (EUR)'), ('USD', 'US-Dollar (USD)'), ('GBP', 'Britisches Pfund (GBP)'), ('CHF', 'Schweizer Franken (CHF)'), ('JPY', 'Japanischer Yen (JPY)')], default='EUR', max_length=3, verbose_name='Währung'),
        ),
        migrations.CreateModel(
            name='UserSettings',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
                ('default_currency', models.CharField(choices=[('EUR', 'Euro (EUR)'), ('USD', 'US-Dollar (USD)'), ('GBP', 'Britisches Pfund (GBP)'), ('CHF', 'Schweizer Franken (CHF)'), ('JPY', 'Japanischer Yen (JPY)')], default='EUR', max_length=3, verbose_name='Standardwährung')),
                ('user', models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, related_name='settings', to=settings.AUTH_USER_MODEL)),
            ],
        ),
    ]
