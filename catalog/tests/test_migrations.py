from datetime import date

from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.test import TransactionTestCase


class MigrationIntegrityTests(TransactionTestCase):
    migrate_from = [('catalog', '0007_genre_translations_and_historical')]
    migrate_to = [('catalog', '0008_data_integrity')]

    def setUp(self):
        self.executor = MigrationExecutor(connection)
        self.executor.migrate(self.migrate_from)
        self.old_apps = self.executor.loader.project_state(self.migrate_from).apps
        self.invalid_genre_ids = []

    def tearDown(self):
        # Remove intentionally invalid fixtures before restoring the latest state.
        if self.invalid_genre_ids:
            Genre = self.old_apps.get_model('catalog', 'Genre')
            Genre.objects.filter(pk__in=self.invalid_genre_ids).delete()
        self.executor.loader.build_graph()
        self.executor.migrate(self.executor.loader.graph.leaf_nodes())
        super().tearDown()

    def migrate_to_latest(self):
        self.executor.loader.build_graph()
        self.executor.migrate(self.migrate_to)
        return self.executor.loader.project_state(self.migrate_to).apps

    def test_upgrade_from_0007_preserves_valid_data(self):
        User = self.old_apps.get_model('auth', 'User')
        Genre = self.old_apps.get_model('catalog', 'Genre')
        Media = self.old_apps.get_model('catalog', 'Media')
        MediaItem = self.old_apps.get_model('catalog', 'MediaItem')
        MediaLoan = self.old_apps.get_model('catalog', 'MediaLoan')

        user = User.objects.create(username='migration-valid')
        media = Media.objects.create(
            title='Upgrade medium',
            media_type='buch',
            owner=user,
        )
        genre = Genre.objects.create(name='Upgrade root')
        media.genres.add(genre)
        item = MediaItem.objects.create(
            media=media,
            item_type='buch',
            title='Upgrade item',
        )
        loan = MediaLoan.objects.create(
            media=media,
            borrower_name='Borrower',
            loan_date=date(2026, 1, 10),
            due_date=date(2026, 1, 20),
        )

        apps = self.migrate_to_latest()
        new_media = apps.get_model('catalog', 'Media').objects.get(pk=media.pk)
        new_item = apps.get_model('catalog', 'MediaItem').objects.get(pk=item.pk)
        new_loan = apps.get_model('catalog', 'MediaLoan').objects.get(pk=loan.pk)
        self.assertEqual(new_media.title, 'Upgrade medium')
        self.assertEqual(new_item.title, 'Upgrade item')
        self.assertEqual(new_loan.due_date, date(2026, 1, 20))
        self.assertEqual(new_media.genres.count(), 1)

        if connection.vendor == 'postgresql':
            with connection.cursor() as cursor:
                cursor.execute(
                    'SELECT tgname FROM pg_trigger WHERE tgname = %s',
                    ['catalog_mediaitem_parent_integrity'],
                )
                self.assertIsNotNone(cursor.fetchone())

    def test_existing_duplicate_roots_block_upgrade_without_data_loss(self):
        Genre = self.old_apps.get_model('catalog', 'Genre')
        first = Genre.objects.create(name='Duplicate upgrade root')
        second = Genre.objects.create(name='Duplicate upgrade root')
        self.invalid_genre_ids = [first.pk, second.pk]

        with self.assertRaises(RuntimeError) as raised:
            self.migrate_to_latest()

        self.assertIn('duplicate root genre', str(raised.exception))
        self.assertEqual(
            Genre.objects.filter(name='Duplicate upgrade root').count(),
            2,
        )
