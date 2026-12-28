from django.db import migrations, models
import django.db.models.deletion


GENRE_TRIGGER_FUNCTION = 'catalog_genre_check_parent'
GENRE_TRIGGER = 'catalog_genre_parent_integrity'


def _hierarchy_problems(apps):
    Genre = apps.get_model('catalog', 'Genre')
    genres = list(Genre.objects.all().order_by('pk'))
    parents = {genre.pk: genre.parent_id for genre in genres}
    problems = []

    for genre in genres:
        if genre.parent_id is None:
            continue
        if genre.parent_id == genre.pk:
            problems.append(f'genre ID {genre.pk}: genre is its own parent')
            continue

        visited = {genre.pk}
        parent_id = genre.parent_id
        while parent_id is not None:
            if parent_id in visited:
                problems.append(
                    f'genre ID {genre.pk}: parent hierarchy contains a cycle'
                )
                break
            visited.add(parent_id)
            if parent_id not in parents:
                problems.append(
                    f'genre ID {genre.pk}: parent ID {parent_id} does not exist'
                )
                break
            parent_id = parents[parent_id]

    return problems


def validate_existing_genres(apps, schema_editor):
    problems = _hierarchy_problems(apps)
    if problems:
        details = '\n'.join(problems[:100])
        if len(problems) > 100:
            details += f'\n... and {len(problems) - 100} more problems'
        raise RuntimeError(
            'Genre hierarchy check failed. No data was changed and no '
            'constraints were added. Resolve these records manually before '
            f'rerunning the migration:\n{details}'
        )


def create_genre_integrity_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    schema_editor.execute(f'''
        CREATE OR REPLACE FUNCTION {GENRE_TRIGGER_FUNCTION}() RETURNS trigger AS $$
        DECLARE
            invalid_id bigint;
        BEGIN
            IF NEW.parent_id IS NULL THEN
                RETURN NEW;
            END IF;

            IF NEW.parent_id = NEW.id THEN
                RAISE EXCEPTION 'A genre cannot be its own parent.'
                    USING ERRCODE = '23514';
            END IF;

            WITH RECURSIVE ancestry(id, parent_id, path) AS (
                SELECT parent.id, parent.parent_id, ARRAY[parent.id]
                FROM catalog_genre AS parent
                WHERE parent.id = NEW.parent_id

                UNION ALL

                SELECT parent.id, parent.parent_id, ancestry.path || parent.id
                FROM catalog_genre AS parent
                JOIN ancestry ON parent.id = ancestry.parent_id
                WHERE NOT parent.id = ANY(ancestry.path)
            )
            SELECT ancestry.id INTO invalid_id
            FROM ancestry
            WHERE ancestry.id = NEW.id
            LIMIT 1;

            IF invalid_id IS NOT NULL THEN
                RAISE EXCEPTION 'The genre hierarchy must not contain cycles.'
                    USING ERRCODE = '23514';
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    ''')
    schema_editor.execute(f'''
        CREATE TRIGGER {GENRE_TRIGGER}
        BEFORE INSERT OR UPDATE ON catalog_genre
        FOR EACH ROW EXECUTE FUNCTION {GENRE_TRIGGER_FUNCTION}();
    ''')


def drop_genre_integrity_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    schema_editor.execute(f'DROP TRIGGER IF EXISTS {GENRE_TRIGGER} ON catalog_genre;')
    schema_editor.execute(f'DROP FUNCTION IF EXISTS {GENRE_TRIGGER_FUNCTION}();')


class Migration(migrations.Migration):
    dependencies = [
        ('catalog', '0008_data_integrity'),
    ]

    operations = [
        migrations.RunPython(
            validate_existing_genres,
            migrations.RunPython.noop,
        ),
        migrations.AlterField(
            model_name='genre',
            name='parent',
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.PROTECT,
                related_name='subgenres',
                to='catalog.genre',
                verbose_name='Parent genre',
            ),
        ),
        migrations.AddConstraint(
            model_name='genre',
            constraint=models.CheckConstraint(
                check=(
                    models.Q(parent__isnull=True)
                    | ~models.Q(parent=models.F('id'))
                ),
                name='genre_parent_not_self',
            ),
        ),
        migrations.RunPython(
            create_genre_integrity_trigger,
            drop_genre_integrity_trigger,
        ),
    ]
