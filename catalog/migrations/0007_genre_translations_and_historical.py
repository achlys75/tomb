from django.db import migrations, models, transaction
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


def _find_one(Genre, GenreTranslation, Media, parent, name, exclude_pk=None):
    """Find a sibling, merging exact duplicates deterministically."""
    matches = Genre.objects.filter(parent=parent, name=name)
    if exclude_pk is not None:
        matches = matches.exclude(pk=exclude_pk)
    matches = list(matches.order_by('pk'))
    if not matches:
        return None

    target = matches[0]
    for duplicate in matches[1:]:
        _merge_genre(Genre, GenreTranslation, Media, duplicate, target)
    return target


def _find_path(Genre, GenreTranslation, Media, path):
    parent = None
    obj = None
    for name in path:
        obj = _find_one(Genre, GenreTranslation, Media, parent, name)
        if obj is None:
            return None
        parent = obj
    return obj


def _get_or_create_path(Genre, GenreTranslation, Media, path):
    parent = None
    obj = None
    for name in path:
        obj = _find_one(Genre, GenreTranslation, Media, parent, name)
        if obj is None:
            obj = Genre.objects.create(parent=parent, name=name)
        parent = obj
    return obj


def _merge_genre(Genre, GenreTranslation, Media, source, target, seen=None):
    """Merge source into target without losing links or creating cycles."""
    if source.pk == target.pk:
        return
    if seen is None:
        seen = set()
    pair = (source.pk, target.pk)
    if pair in seen:
        raise RuntimeError(f'Cycle while merging genres {source.pk} and {target.pk}')
    seen.add(pair)

    ancestor_id = target.parent_id
    ancestors = {target.pk}
    while ancestor_id is not None:
        if ancestor_id == source.pk:
            raise RuntimeError(
                f'Cannot merge genre {source.pk} into its descendant {target.pk}'
            )
        if ancestor_id in ancestors:
            raise RuntimeError(f'Cycle in genre hierarchy at ID {ancestor_id}')
        ancestors.add(ancestor_id)
        ancestor_id = Genre.objects.filter(pk=ancestor_id).values_list(
            'parent_id', flat=True,
        ).first()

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
        elif target_translation.name != translation.name:
            raise RuntimeError(
                f'Conflicting translations for genre {target.pk} and '
                f'language {translation.language!r}'
            )
        else:
            # The same translation already exists on the target.
            translation.delete()

    for child in list(Genre.objects.filter(parent=source).order_by('pk')):
        target_child = _find_one(
            Genre, GenreTranslation, Media, target, child.name,
            exclude_pk=child.pk,
        )
        if target_child is None:
            child.parent = target
            child.save(update_fields=['parent'])
        else:
            _merge_genre(
                Genre, GenreTranslation, Media, child, target_child, seen,
            )

    source.delete()


def _rename_genre(Genre, GenreTranslation, Media, path, new_name):
    obj = _find_path(Genre, GenreTranslation, Media, path)
    if obj is None or obj.name == new_name:
        return

    duplicate = _find_one(
        Genre, GenreTranslation, Media, obj.parent, new_name,
        exclude_pk=obj.pk,
    )
    if duplicate is not None:
        _merge_genre(Genre, GenreTranslation, Media, obj, duplicate)
    else:
        obj.name = new_name
        obj.save(update_fields=['name'])


def forwards(apps, schema_editor):
    with transaction.atomic(using=schema_editor.connection.alias):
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
            _get_or_create_path(
                Genre, GenreTranslation, Media, path + ('Prehistoric',),
            )

        for path, german_name in TRANSLATION_OVERRIDES.items():
            obj = _find_path(Genre, GenreTranslation, Media, path)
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
