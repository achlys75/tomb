from django.db import migrations, models
import django.db.models.deletion


RENAMES = {
    ('Fiction', 'Historical Novel'): 'Historical',
    ('Fiction', 'Adventure Fiction'): 'Adventure',
    ('Fiction', 'Romance Novel'): 'Romance',
    ('Film and Series', 'Historical Film'): 'Historical',
    ('Film and Series', 'Adventure Film'): 'Adventure',
    ('Film and Series', 'War Film'): 'War',
}

PREHISTORIC_PARENTS = [
    ('Fiction', 'Historical'),
    ('Film and Series', 'Historical'),
    ('Roleplaying game', 'Historical'),
    ('Video game', 'Historical'),
    ('Non-fiction', 'History'),
]

TRANSLATION_OVERRIDES = {
    ('Fiction', 'Historical'): 'Historisch',
    ('Fiction', 'Historical', 'Prehistoric'): 'Prähistorisch',
    ('Fiction', 'Adventure'): 'Abenteuer',
    ('Fiction', 'Romance'): 'Romantik',
    ('Non-fiction', 'History', 'Prehistoric'): 'Vorgeschichte',
    ('Film and Series', 'Historical'): 'Historisch',
    ('Film and Series', 'Historical', 'Prehistoric'): 'Prähistorisch',
    ('Film and Series', 'Adventure'): 'Abenteuer',
    ('Film and Series', 'War'): 'Krieg',
    ('Roleplaying game', 'Historical'): 'Historisch',
    ('Roleplaying game', 'Historical', 'Prehistoric'): 'Prähistorisch',
    ('Video game', 'Historical'): 'Historisch',
    ('Video game', 'Historical', 'Prehistoric'): 'Prähistorisch',
}


def _find_path(Genre, path):
    parent = None
    obj = None
    for name in path:
        obj = Genre.objects.filter(parent=parent, name=name).first()
        if obj is None:
            return None
        parent = obj
    return obj


def _get_or_create_path(Genre, path):
    parent = None
    obj = None
    for name in path:
        obj = Genre.objects.filter(parent=parent, name=name).first()
        if obj is None:
            obj = Genre.objects.create(parent=parent, name=name)
        parent = obj
    return obj


def _merge_genre(Genre, GenreTranslation, Media, source, target):
    """Merge source into target without losing links, translations or children."""
    through = Media.genres.through
    for link in through.objects.filter(genre_id=source.pk):
        through.objects.get_or_create(
            media_id=link.media_id,
            genre_id=target.pk,
        )
    through.objects.filter(genre_id=source.pk).delete()

    for translation in list(GenreTranslation.objects.filter(genre=source)):
        target_translation = GenreTranslation.objects.filter(
            genre=target,
            language=translation.language,
        ).first()
        if target_translation is None:
            translation.genre = target
            translation.save(update_fields=['genre'])

    for child in list(Genre.objects.filter(parent=source)):
        target_child = Genre.objects.filter(
            parent=target,
            name=child.name,
        ).exclude(pk=child.pk).first()
        if target_child is None:
            child.parent = target
            child.save(update_fields=['parent'])
        else:
            _merge_genre(Genre, GenreTranslation, Media, child, target_child)

    source.delete()


def _rename_genre(Genre, GenreTranslation, Media, path, new_name):
    obj = _find_path(Genre, path)
    if obj is None or obj.name == new_name:
        return

    duplicate = Genre.objects.filter(
        parent=obj.parent,
        name=new_name,
    ).exclude(pk=obj.pk).first()
    if duplicate is not None:
        _merge_genre(Genre, GenreTranslation, Media, obj, duplicate)
    else:
        obj.name = new_name
        obj.save(update_fields=['name'])


def forwards(apps, schema_editor):
    Genre = apps.get_model('catalog', 'Genre')
    GenreTranslation = apps.get_model('catalog', 'GenreTranslation')
    Media = apps.get_model('catalog', 'Media')

    for path, new_name in sorted(
        RENAMES.items(),
        key=lambda item: len(item[0]),
        reverse=True,
    ):
        _rename_genre(Genre, GenreTranslation, Media, path, new_name)

    for path in PREHISTORIC_PARENTS:
        _get_or_create_path(Genre, path + ('Prehistoric',))

    for path, german_name in TRANSLATION_OVERRIDES.items():
        obj = _find_path(Genre, path)
        if obj is not None:
            GenreTranslation.objects.update_or_create(
                genre=obj,
                language='de',
                defaults={'name': german_name},
            )


class Migration(migrations.Migration):
    dependencies = [
        ('catalog', '0006_english_genre_names'),
    ]

    operations = [
        migrations.CreateModel(
            name='GenreTranslation',
            fields=[
                (
                    'id',
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name='ID',
                    ),
                ),
                (
                    'language',
                    models.CharField(
                        choices=[('de', 'Deutsch'), ('en', 'English')],
                        max_length=5,
                        verbose_name='Language',
                    ),
                ),
                (
                    'name',
                    models.CharField(max_length=100, verbose_name='Translated name'),
                ),
                (
                    'genre',
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name='translations',
                        to='catalog.genre',
                        verbose_name='Genre',
                    ),
                ),
            ],
            options={
                'verbose_name': 'Genre translation',
                'verbose_name_plural': 'Genre translations',
            },
        ),
        migrations.AddConstraint(
            model_name='genretranslation',
            constraint=models.UniqueConstraint(
                fields=('genre', 'language'),
                name='unique_genre_translation_language',
            ),
        ),
        # Newly created nodes cannot be distinguished reliably from pre-existing
        # ones during a rollback, so this data restructuring is irreversible.
        migrations.RunPython(forwards),
    ]
