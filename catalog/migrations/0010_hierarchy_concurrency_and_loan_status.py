from django.db import migrations, models


GENRE_TRIGGER_FUNCTION = 'catalog_genre_check_parent'
ITEM_TRIGGER_FUNCTION = 'catalog_mediaitem_check_parent'
GENRE_LOCK = "hashtextextended('catalog_genre_parent_integrity', 0)"
ITEM_LOCK = "hashtextextended('catalog_mediaitem_parent_integrity', 0)"


def validate_loan_status(apps, schema_editor):
    """Block the constraint when existing rows need manual correction."""
    MediaLoan = apps.get_model('catalog', 'MediaLoan')
    problems = []
    for loan in MediaLoan.objects.all().order_by('pk'):
        valid = (
            loan.status == 'returned' and loan.return_date is not None
        ) or (
            loan.status in ('out', 'overdue') and loan.return_date is None
        )
        if not valid:
            problems.append(
                f'loan ID {loan.pk}: status {loan.status!r} does not match '
                f'return_date {loan.return_date}'
            )
    if problems:
        details = '\n'.join(problems[:100])
        if len(problems) > 100:
            details += f'\n... and {len(problems) - 100} more problems'
        raise RuntimeError(
            'Loan status check failed. No data was changed and no constraint '
            'was added. Resolve these records manually before rerunning the '
            f'migration:\n{details}'
        )


def _genre_function_sql(locked):
    lock_block = ''
    if locked:
        lock_block = f'''
            -- Serialize hierarchy changes. After waiting for this transaction
            -- lock, READ COMMITTED queries see previously committed changes.
            IF TG_OP = 'INSERT' THEN
                PERFORM pg_advisory_xact_lock({GENRE_LOCK});
            ELSIF NEW.parent_id IS DISTINCT FROM OLD.parent_id THEN
                PERFORM pg_advisory_xact_lock({GENRE_LOCK});
            END IF;
        '''
    return f'''
        CREATE OR REPLACE FUNCTION {GENRE_TRIGGER_FUNCTION}() RETURNS trigger AS $$
        DECLARE
            invalid_id bigint;
        BEGIN
            {lock_block}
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
    '''


def _item_function_sql(locked):
    lock_block = ''
    if locked:
        lock_block = f'''
            -- Serialize parent and media changes for the same reason as genres.
            IF TG_OP = 'INSERT' THEN
                PERFORM pg_advisory_xact_lock({ITEM_LOCK});
            ELSIF NEW.parent_item_id IS DISTINCT FROM OLD.parent_item_id
               OR NEW.media_id IS DISTINCT FROM OLD.media_id THEN
                PERFORM pg_advisory_xact_lock({ITEM_LOCK});
            END IF;
        '''
    return f'''
        CREATE OR REPLACE FUNCTION {ITEM_TRIGGER_FUNCTION}()
        RETURNS trigger AS $$
        DECLARE
            invalid_id bigint;
        BEGIN
            {lock_block}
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
    '''


def create_hierarchy_locks(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    schema_editor.execute(_genre_function_sql(locked=True))
    schema_editor.execute(_item_function_sql(locked=True))


def restore_hierarchy_functions(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    schema_editor.execute(_genre_function_sql(locked=False))
    schema_editor.execute(_item_function_sql(locked=False))


class Migration(migrations.Migration):
    dependencies = [
        ('catalog', '0009_genre_hierarchy_integrity'),
    ]

    operations = [
        migrations.RunPython(validate_loan_status, migrations.RunPython.noop),
        migrations.AddConstraint(
            model_name='medialoan',
            constraint=models.CheckConstraint(
                check=(
                    models.Q(status='returned', return_date__isnull=False)
                    | models.Q(
                        status__in=['out', 'overdue'],
                        return_date__isnull=True,
                    )
                ),
                name='loan_status_matches_return_date',
            ),
        ),
        migrations.RunPython(
            create_hierarchy_locks,
            restore_hierarchy_functions,
        ),
    ]
