from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.db.models.deletion import ProtectedError
from django.test import TransactionTestCase


class GenreHierarchyMigrationTests(TransactionTestCase):
    migrate_from = [('catalog', '0008_data_integrity')]
    migrate_to = [('catalog', '0009_genre_hierarchy_integrity')]

    def setUp(self):
        self.executor = MigrationExecutor(connection)
        self.executor.migrate(self.migrate_from)
        self.old_apps = self.executor.loader.project_state(self.migrate_from).apps
        self.invalid_genre_ids = []

    def tearDown(self):
        if self.invalid_genre_ids:
            Genre = self.old_apps.get_model('catalog', 'Genre')
            Genre.objects.filter(pk__in=self.invalid_genre_ids).update(parent_id=None)
            Genre.objects.filter(pk__in=self.invalid_genre_ids).delete()
        self.executor.loader.build_graph()
        self.executor.migrate(self.executor.loader.graph.leaf_nodes())
        super().tearDown()

    def migrate_to_latest(self):
        self.executor.loader.build_graph()
        self.executor.migrate(self.migrate_to)
        return self.executor.loader.project_state(self.migrate_to).apps

    def test_upgrade_preserves_valid_hierarchy_and_assignments(self):
        User = self.old_apps.get_model('auth', 'User')
        Genre = self.old_apps.get_model('catalog', 'Genre')
        Media = self.old_apps.get_model('catalog', 'Media')

        user = User.objects.create(username='genre-migration-valid')
        root = Genre.objects.create(name='Migration root')
        child = Genre.objects.create(name='Migration child', parent=root)
        media = Media.objects.create(
            title='Migration medium',
            media_type='buch',
            owner=user,
        )
        media.genres.add(child)

        apps = self.migrate_to_latest()
        NewGenre = apps.get_model('catalog', 'Genre')
        new_root = NewGenre.objects.get(pk=root.pk)
        new_child = NewGenre.objects.get(pk=child.pk)
        self.assertEqual(new_child.parent_id, root.pk)
        self.assertEqual(new_child.media.count(), 1)
        with self.assertRaises(ProtectedError):
            new_root.delete()

        if connection.vendor == 'postgresql':
            with connection.cursor() as cursor:
                cursor.execute(
                    'SELECT tgname FROM pg_trigger WHERE tgname = %s',
                    ['catalog_genre_parent_integrity'],
                )
                self.assertIsNotNone(cursor.fetchone())

    def test_existing_cycle_blocks_upgrade_without_data_loss(self):
        Genre = self.old_apps.get_model('catalog', 'Genre')
        root = Genre.objects.create(name='Cycle migration root')
        child = Genre.objects.create(name='Cycle migration child', parent=root)
        Genre.objects.filter(pk=root.pk).update(parent_id=child.pk)
        self.invalid_genre_ids = [root.pk, child.pk]

        with self.assertRaises(RuntimeError) as raised:
            self.migrate_to_latest()

        self.assertIn('cycle', str(raised.exception))
        root.refresh_from_db()
        child.refresh_from_db()
        self.assertEqual(root.parent_id, child.pk)
        self.assertEqual(child.parent_id, root.pk)
