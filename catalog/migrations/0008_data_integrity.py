from django.db import migrations, models


ITEM_TRIGGER_FUNCTION = 'catalog_mediaitem_check_parent'
ITEM_TRIGGER = 'catalog_mediaitem_parent_integrity'


def _integrity_problems(apps):
    """Return existing violations without changing any user data."""
    Genre = apps.get_model('catalog', 'Genre')
    MediaItem = apps.get_model('catalog', 'MediaItem')
    MediaLoan = apps.get_model('catalog', 'MediaLoan')
    problems = []

    root_names = {}
    for genre in Genre.objects.filter(parent__isnull=True).order_by('pk'):
        root_names.setdefault(genre.name, []).append(genre.pk)
    for name, ids in root_names.items():
        if len(ids) > 1:
            problems.append(f'duplicate root genre {name!r}: IDs {ids}')

    for loan in MediaLoan.objects.all().order_by('pk'):
        if loan.due_date is not None and loan.due_date < loan.loan_date:
            problems.append(
                f'loan ID {loan.pk}: due_date {loan.due_date} is before '
                f'loan_date {loan.loan_date}'
            )
        if loan.return_date is not None and loan.return_date < loan.loan_date:
            problems.append(
                f'loan ID {loan.pk}: return_date {loan.return_date} is before '
                f'loan_date {loan.loan_date}'
            )

    items = list(MediaItem.objects.all().order_by('pk'))
    items_by_id = {item.pk: item for item in items}
    for item in items:
        if item.parent_item_id is None:
            continue
        if item.parent_item_id == item.pk:
            problems.append(f'item ID {item.pk}: item is its own parent')
            continue

        visited = {item.pk}
        parent_id = item.parent_item_id
        while parent_id is not None:
            if parent_id in visited:
                problems.append(f'item ID {item.pk}: parent hierarchy contains a cycle')
                break
            visited.add(parent_id)
            parent = items_by_id.get(parent_id)
            if parent is None:
                problems.append(f'item ID {item.pk}: parent ID {parent_id} does not exist')
                break
            if parent.media_id != item.media_id:
                problems.append(
                    f'item ID {item.pk}: parent ID {parent.pk} belongs to a different medium'
                )
                break
            parent_id = parent.parent_item_id

    return problems


def validate_existing_data(apps, schema_editor):
    problems = _integrity_problems(apps)
    if problems:
        details = '\n'.join(problems[:100])
        if len(problems) > 100:
            details += f'\n... and {len(problems) - 100} more problems'
        raise RuntimeError(
            'Data integrity check failed. No data was changed and no constraints '
            'were added. Resolve these records manually before rerunning the '
            f'migration:\n{details}'
        )


def create_item_integrity_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return

    schema_editor.execute(f'''
        CREATE OR REPLACE FUNCTION {ITEM_TRIGGER_FUNCTION}()
        RETURNS trigger AS $$
        DECLARE
            invalid_id bigint;
        BEGIN
            IF TG_OP = 'UPDATE' AND NEW.media_id IS DISTINCT FROM OLD.media_id THEN
                IF EXISTS (
                    SELECT 1 FROM catalog_mediaitem AS child
                    WHERE child.parent_item_id = NEW.id
                      AND child.media_id <> NEW.media_id
                ) THEN
                    RAISE EXCEPTION 'Children of an item must belong to the same medium.' USING ERRCODE = '23514';
                END IF;
            END IF;

            IF NEW.parent_item_id IS NULL THEN
                RETURN NEW;
            END IF;

            IF NEW.parent_item_id = NEW.id THEN
                RAISE EXCEPTION 'An item cannot be its own parent.' USING ERRCODE = '23514';
            END IF;

            WITH RECURSIVE ancestry AS (
                SELECT parent.id, parent.parent_item_id, parent.media_id,
                       ARRAY[parent.id] AS path
                FROM catalog_mediaitem AS parent
                WHERE parent.id = NEW.parent_item_id

                UNION ALL

                SELECT parent.id, parent.parent_item_id, parent.media_id,
                       ancestry.path || parent.id
                FROM catalog_mediaitem AS parent
                JOIN ancestry ON parent.id = ancestry.parent_item_id
                WHERE NOT (parent.id = ANY (ancestry.path))
            )
            SELECT ancestry.id INTO invalid_id
            FROM ancestry
            WHERE ancestry.id = NEW.id
               OR ancestry.media_id <> NEW.media_id
            LIMIT 1;

            IF invalid_id IS NOT NULL THEN
                RAISE EXCEPTION 'The parent item must belong to the same medium and the hierarchy must not contain cycles.' USING ERRCODE = '23514';
            END IF;

            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
    ''')
    schema_editor.execute(f'''
        CREATE TRIGGER {ITEM_TRIGGER}
        BEFORE INSERT OR UPDATE ON catalog_mediaitem
        FOR EACH ROW
        EXECUTE FUNCTION {ITEM_TRIGGER_FUNCTION}();
    ''')


def drop_item_integrity_trigger(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return

    schema_editor.execute(f'DROP TRIGGER IF EXISTS {ITEM_TRIGGER} ON catalog_mediaitem;')
    schema_editor.execute(f'DROP FUNCTION IF EXISTS {ITEM_TRIGGER_FUNCTION}();')


class Migration(migrations.Migration):
    dependencies = [
        ('catalog', '0007_genre_translations_and_historical'),
    ]

    operations = [
        migrations.RunPython(validate_existing_data, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='genre',
            constraint=models.UniqueConstraint(
                condition=models.Q(parent__isnull=True),
                fields=('name',),
                name='unique_root_genre_name',
            ),
        ),
        migrations.AddConstraint(
            model_name='mediaitem',
            constraint=models.CheckConstraint(
                check=(
                    models.Q(parent_item__isnull=True)
                    | ~models.Q(parent_item=models.F('id'))
                ),
                name='item_parent_not_self',
            ),
        ),
        migrations.AddConstraint(
            model_name='medialoan',
            constraint=models.CheckConstraint(
                check=(
                    models.Q(due_date__isnull=True)
                    | models.Q(due_date__gte=models.F('loan_date'))
                ),
                name='loan_due_date_gte_loan_date',
            ),
        ),
        migrations.AddConstraint(
            model_name='medialoan',
            constraint=models.CheckConstraint(
                check=(
                    models.Q(return_date__isnull=True)
                    | models.Q(return_date__gte=models.F('loan_date'))
                ),
                name='loan_return_date_gte_loan_date',
            ),
        ),
        migrations.RunPython(create_item_integrity_trigger, drop_item_integrity_trigger),
    ]
