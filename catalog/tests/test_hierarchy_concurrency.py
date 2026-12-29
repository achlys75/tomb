import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

from django.contrib.auth.models import User
from django.db import IntegrityError, connection, connections, transaction
from django.test import TransactionTestCase

from catalog.models import Genre, Media, MediaItem, MediaType


class PostgreSQLHierarchyConcurrencyTests(TransactionTestCase):
    def setUp(self):
        if connection.vendor != 'postgresql':
            self.skipTest('Advisory hierarchy locks are PostgreSQL-specific.')
        self.user = User.objects.create_user(username='concurrency-user')
        self.media = Media.objects.create(
            title='Concurrency medium',
            media_type=MediaType.BUCH,
            owner=self.user,
        )

    def run_concurrent_updates(self, model, parent_field, updates):
        barrier = Barrier(len(updates))

        def update(parent_pk, parent_id):
            try:
                with transaction.atomic():
                    barrier.wait(timeout=15)
                    model.objects.filter(pk=parent_pk).update(
                        **{parent_field: parent_id}
                    )
                    # Keep the transaction and its advisory lock visible while
                    # the other workers attempt their conflicting updates.
                    time.sleep(0.2)
                return None
            except Exception as exc:
                return exc
            finally:
                connections['default'].close()

        with ThreadPoolExecutor(max_workers=len(updates)) as executor:
            futures = [
                executor.submit(update, parent_pk, parent_id)
                for parent_pk, parent_id in updates
            ]
            return [future.result(timeout=30) for future in futures]

    def assert_cycle_rejected_without_deadlock(self, results):
        self.assertTrue(
            all(result is None or isinstance(result, IntegrityError) for result in results),
            f'Expected only successful updates or integrity errors, got: {results!r}',
        )
        self.assertTrue(
            any(isinstance(result, IntegrityError) for result in results),
            f'Expected an integrity error, got: {results!r}',
        )

    def assert_acyclic(self, model, parent_field):
        parents = dict(model.objects.values_list('pk', parent_field))
        for start in parents:
            seen = set()
            current = start
            while current is not None:
                self.assertNotIn(current, seen, 'Hierarchy contains a cycle')
                seen.add(current)
                current = parents.get(current)

    def test_parallel_genre_changes_cannot_create_four_node_cycle(self):
        genres = [
            Genre.objects.create(name=f'Concurrent genre {index}')
            for index in range(4)
        ]
        updates = [
            (genres[index].pk, genres[(index + 1) % 4].pk)
            for index in range(4)
        ]
        results = self.run_concurrent_updates(Genre, 'parent_id', updates)
        self.assert_cycle_rejected_without_deadlock(results)
        self.assert_acyclic(Genre, 'parent_id')

    def test_parallel_item_changes_cannot_create_cycle(self):
        first = MediaItem.objects.create(
            media=self.media,
            item_type=MediaItem.ItemType.BUCH,
            title='Concurrent item first',
        )
        second = MediaItem.objects.create(
            media=self.media,
            item_type=MediaItem.ItemType.BUCH,
            title='Concurrent item second',
        )
        results = self.run_concurrent_updates(
            MediaItem,
            'parent_item_id',
            [(first.pk, second.pk), (second.pk, first.pk)],
        )
        self.assert_cycle_rejected_without_deadlock(results)
        self.assert_acyclic(MediaItem, 'parent_item_id')
