from datetime import date

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class Version014MigrationTests(TransactionTestCase):
    migrate_from = [('catalog', '0009_genre_hierarchy_integrity')]
    migrate_to = [('catalog', '0010_hierarchy_concurrency_and_loan_status')]

    def setUp(self):
        self.executor = MigrationExecutor(connection)
        self.executor.migrate(self.migrate_from)
        self.old_apps = self.executor.loader.project_state(self.migrate_from).apps
        self.invalid_loan_ids = []

    def tearDown(self):
        if self.invalid_loan_ids:
            MediaLoan = self.old_apps.get_model('catalog', 'MediaLoan')
            MediaLoan.objects.filter(pk__in=self.invalid_loan_ids).delete()
        self.executor.loader.build_graph()
        self.executor.migrate(self.executor.loader.graph.leaf_nodes())
        super().tearDown()

    def migrate_to_latest(self):
        self.executor.loader.build_graph()
        self.executor.migrate(self.migrate_to)
        return self.executor.loader.project_state(self.migrate_to).apps

    def make_media(self):
        User = self.old_apps.get_model('auth', 'User')
        Media = self.old_apps.get_model('catalog', 'Media')
        user = User.objects.create(username='v014-migration-user')
        return Media.objects.create(
            title='v0.1.4 migration medium',
            media_type='buch',
            owner=user,
        )

    def test_upgrade_preserves_valid_loan_and_installs_locks(self):
        MediaLoan = self.old_apps.get_model('catalog', 'MediaLoan')
        media = self.make_media()
        loan = MediaLoan.objects.create(
            media=media,
            borrower_name='Borrower',
            loan_date=date(2026, 1, 10),
            return_date=date(2026, 1, 12),
            status='returned',
        )
        apps = self.migrate_to_latest()
        new_loan = apps.get_model('catalog', 'MediaLoan').objects.get(pk=loan.pk)
        self.assertEqual(new_loan.status, 'returned')
        self.assertEqual(new_loan.return_date, date(2026, 1, 12))

        if connection.vendor == 'postgresql':
            with connection.cursor() as cursor:
                for function in (
                    'catalog_genre_check_parent',
                    'catalog_mediaitem_check_parent',
                ):
                    cursor.execute(
                        'SELECT pg_get_functiondef(%s::regprocedure)',
                        [f'{function}()'],
                    )
                    definition = cursor.fetchone()[0]
                    self.assertNotIn('pg_advisory_xact_lock', definition)
                for function in (
                    'catalog_genre_hierarchy_lock',
                    'catalog_mediaitem_hierarchy_lock',
                ):
                    cursor.execute(
                        'SELECT pg_get_functiondef(%s::regprocedure)',
                        [f'{function}()'],
                    )
                    definition = cursor.fetchone()[0]
                    self.assertIn('pg_advisory_xact_lock', definition)
                for trigger in (
                    'catalog_genre_hierarchy_serialize',
                    'catalog_mediaitem_hierarchy_serialize',
                ):
                    cursor.execute(
                        'SELECT pg_get_triggerdef(oid) FROM pg_trigger '
                        'WHERE tgname = %s',
                        [trigger],
                    )
                    row = cursor.fetchone()
                    self.assertIsNotNone(row)
                    self.assertIn('FOR EACH STATEMENT', row[0])

    def test_inconsistent_loan_blocks_upgrade_without_data_loss(self):
        MediaLoan = self.old_apps.get_model('catalog', 'MediaLoan')
        media = self.make_media()
        loan = MediaLoan.objects.create(
            media=media,
            borrower_name='Borrower',
            loan_date=date(2026, 1, 10),
            status='returned',
            return_date=None,
        )
        self.invalid_loan_ids = [loan.pk]
        with self.assertRaises(RuntimeError) as raised:
            self.migrate_to_latest()
        self.assertIn('Loan status check failed', str(raised.exception))
        self.assertTrue(MediaLoan.objects.filter(pk=loan.pk).exists())
