from django.db import migrations, models


GENRE_TRIGGER_FUNCTION = 'catalog_genre_check_parent'
ITEM_TRIGGER_FUNCTION = 'catalog_mediaitem_check_parent'
GENRE_LOCK_FUNCTION = 'catalog_genre_hierarchy_lock'
ITEM_LOCK_FUNCTION = 'catalog_mediaitem_hierarchy_lock'
GENRE_LOCK_TRIGGER = 'catalog_genre_hierarchy_serialize'
ITEM_LOCK_TRIGGER = 'catalog_mediaitem_hierarchy_serialize'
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


def _genre_function_sql():
    return f'''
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
    '''


def _item_function_sql():
    return f'''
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
    '''


def _lock_function_sql(function_name, lock_expression):
    return f'''
        CREATE OR REPLACE FUNCTION {function_name}() RETURNS trigger AS $$
        BEGIN
            PERFORM pg_advisory_xact_lock({lock_expression});
            RETURN NULL;
        END;
        $$ LANGUAGE plpgsql;
    '''


def _lock_trigger_sql(trigger_name, function_name, table_name, columns):
    return f'''
        CREATE TRIGGER {trigger_name}
        BEFORE INSERT OR UPDATE OF {columns} ON {table_name}
        FOR EACH STATEMENT EXECUTE FUNCTION {function_name}();
    '''


def create_hierarchy_locks(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return

    # A row-level BEFORE UPDATE trigger runs only after PostgreSQL has locked
    # the target row. Taking the advisory lock there can deadlock with foreign
    # key checks on rows locked by other transactions. Statement-level BEFORE
    # triggers acquire the advisory lock before any row or foreign-key lock.
    schema_editor.execute(_genre_function_sql())
    schema_editor.execute(_item_function_sql())
    schema_editor.execute(_lock_function_sql(GENRE_LOCK_FUNCTION, GENRE_LOCK))
    schema_editor.execute(_lock_function_sql(ITEM_LOCK_FUNCTION, ITEM_LOCK))
    schema_editor.execute(_lock_trigger_sql(
        GENRE_LOCK_TRIGGER,
        GENRE_LOCK_FUNCTION,
        'catalog_genre',
        'parent_id',
    ))
    schema_editor.execute(_lock_trigger_sql(
        ITEM_LOCK_TRIGGER,
        ITEM_LOCK_FUNCTION,
        'catalog_mediaitem',
        'parent_item_id, media_id',
    ))


def restore_hierarchy_functions(apps, schema_editor):
    if schema_editor.connection.vendor != 'postgresql':
        return
    for trigger_name, table_name in (
        (GENRE_LOCK_TRIGGER, 'catalog_genre'),
        (ITEM_LOCK_TRIGGER, 'catalog_mediaitem'),
    ):
        schema_editor.execute(
            f'DROP TRIGGER IF EXISTS {trigger_name} ON {table_name};'
        )
    for function_name in (GENRE_LOCK_FUNCTION, ITEM_LOCK_FUNCTION):
        schema_editor.execute(f'DROP FUNCTION IF EXISTS {function_name}();')
    schema_editor.execute(_genre_function_sql())
    schema_editor.execute(_item_function_sql())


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
