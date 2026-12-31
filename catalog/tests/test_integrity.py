from datetime import date
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.db import IntegrityError, connection, transaction
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from catalog.models import BookDetail, Genre, Media, MediaItem, MediaLoan, MediaType


def make_media(owner, title='Medium'):
    return Media.objects.create(
        title=title,
        media_type=MediaType.BUCH,
        owner=owner,
    )


def make_item(media, title, parent=None):
    return MediaItem.objects.create(
        media=media,
        parent_item=parent,
        item_type=MediaItem.ItemType.BUCH,
        title=title,
    )


class IntegrityValidationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username='integrity-user')
        cls.media = make_media(cls.user, 'First medium')
        cls.other_media = make_media(cls.user, 'Second medium')

    def test_duplicate_root_genre_is_rejected_by_validation(self):
        Genre.objects.create(name='Unique validation root')
        with self.assertRaises(ValidationError):
            Genre(name='Unique validation root').full_clean()

    def test_item_rejects_itself_as_parent(self):
        item = make_item(self.media, 'Item')
        item.parent_item = item
        with self.assertRaises(ValidationError):
            item.save()

    def test_item_rejects_parent_from_another_medium(self):
        parent = make_item(self.media, 'Parent')
        item = make_item(self.other_media, 'Item')
        item.parent_item = parent
        with self.assertRaises(ValidationError):
            item.save()

    def test_item_rejects_indirect_cycle(self):
        first = make_item(self.media, 'First')
        second = make_item(self.media, 'Second', parent=first)
        first.parent_item = second
        with self.assertRaises(ValidationError):
            first.save()

    def test_item_rejects_media_change_with_children(self):
        parent = make_item(self.media, 'Parent')
        make_item(self.media, 'Child', parent=parent)
        parent.media = self.other_media
        with self.assertRaises(ValidationError):
            parent.save()

    def test_loan_rejects_due_date_before_loan_date(self):
        loan = MediaLoan(
            media=self.media,
            borrower_name='Borrower',
            loan_date=date(2026, 1, 10),
            due_date=date(2026, 1, 9),
        )
        with self.assertRaises(ValidationError):
            loan.save()

    def test_loan_rejects_return_date_before_loan_date(self):
        loan = MediaLoan(
            media=self.media,
            borrower_name='Borrower',
            loan_date=date(2026, 1, 10),
            return_date=date(2026, 1, 9),
            status='returned',
        )
        with self.assertRaises(ValidationError):
            loan.save()

    def test_loan_allows_return_before_due_date(self):
        loan = MediaLoan.objects.create(
            media=self.media,
            borrower_name='Borrower',
            loan_date=date(2026, 1, 10),
            due_date=date(2026, 1, 20),
            return_date=date(2026, 1, 12),
            status='returned',
        )
        self.assertEqual(loan.return_date, date(2026, 1, 12))


class DatabaseConstraintTests(TransactionTestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='constraint-user')
        self.media = make_media(self.user, 'Constraint medium')
        self.other_media = make_media(self.user, 'Other constraint medium')

    def assert_integrity_error(self, callback):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                callback()

    def test_root_genre_names_are_unique_in_the_database(self):
        self.assert_integrity_error(lambda: Genre.objects.bulk_create([
            Genre(name='Duplicate root'),
            Genre(name='Duplicate root'),
        ]))
        self.assertFalse(Genre.objects.filter(name='Duplicate root').exists())

    def test_due_date_constraint_bypasses_model_save(self):
        self.assert_integrity_error(lambda: MediaLoan.objects.bulk_create([
            MediaLoan(
                media=self.media,
                borrower_name='Borrower',
                loan_date=date(2026, 1, 10),
                due_date=date(2026, 1, 9),
            ),
        ]))

    def test_return_date_constraint_bypasses_model_save(self):
        self.assert_integrity_error(lambda: MediaLoan.objects.bulk_create([
            MediaLoan(
                media=self.media,
                borrower_name='Borrower',
                loan_date=date(2026, 1, 10),
                return_date=date(2026, 1, 9),
                status='returned',
            ),
        ]))

    def test_self_parent_constraint_bypasses_model_save(self):
        item = make_item(self.media, 'Item')
        self.assert_integrity_error(
            lambda: MediaItem.objects.filter(pk=item.pk).update(parent_item_id=item.pk)
        )

    def test_genre_self_parent_constraint_bypasses_model_save(self):
        genre = Genre.objects.create(name='Database genre root')
        self.assert_integrity_error(
            lambda: Genre.objects.filter(pk=genre.pk).update(parent_id=genre.pk)
        )

    def test_postgresql_trigger_rejects_genre_indirect_cycle(self):
        if not self.is_postgresql:
            self.skipTest('The recursive integrity trigger is PostgreSQL-specific.')
        root = Genre.objects.create(name='Database cycle root')
        child = Genre.objects.create(name='Database cycle child', parent=root)
        self.assert_integrity_error(
            lambda: Genre.objects.filter(pk=root.pk).update(parent_id=child.pk)
        )

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.is_postgresql = connection.vendor == 'postgresql'

    def test_postgresql_trigger_rejects_indirect_cycle(self):
        if not self.is_postgresql:
            self.skipTest('The recursive integrity trigger is PostgreSQL-specific.')
        first = make_item(self.media, 'First')
        second = make_item(self.media, 'Second', parent=first)
        self.assert_integrity_error(
            lambda: MediaItem.objects.filter(pk=first.pk).update(parent_item_id=second.pk)
        )

    def test_postgresql_trigger_rejects_cross_medium_parent(self):
        if not self.is_postgresql:
            self.skipTest('The recursive integrity trigger is PostgreSQL-specific.')
        parent = make_item(self.media, 'Parent')
        item = make_item(self.other_media, 'Item')
        self.assert_integrity_error(
            lambda: MediaItem.objects.filter(pk=item.pk).update(parent_item_id=parent.pk)
        )

    def test_postgresql_trigger_rejects_media_change_with_children(self):
        if not self.is_postgresql:
            self.skipTest('The recursive integrity trigger is PostgreSQL-specific.')
        parent = make_item(self.media, 'Parent')
        make_item(self.media, 'Child', parent=parent)
        self.assert_integrity_error(
            lambda: MediaItem.objects.filter(pk=parent.pk).update(media_id=self.other_media.pk)
        )


class MediaTransactionTests(TransactionTestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='transaction-user')
        self.client.force_login(self.user)
        self.genre = Genre.objects.create(name='Transaction genre')

    def payload(self, title, author='Author'):
        return {
            'title': title,
            'media_type': MediaType.BUCH,
            'currency': 'EUR',
            'is_physical': 'on',
            'genres': [str(self.genre.pk)],
            'author': author,
        }

    def test_media_create_rolls_back_all_writes_on_detail_error(self):
        links_before = Media.genres.through.objects.count()
        with patch('catalog.models.BookDetail.save', side_effect=RuntimeError('test rollback')):
            with self.assertRaises(RuntimeError):
                self.client.post(reverse('catalog:create'), self.payload('Rollback create'))

        self.assertFalse(Media.objects.filter(title='Rollback create').exists())
        self.assertEqual(Media.genres.through.objects.count(), links_before)

    def test_media_edit_rolls_back_all_writes_on_detail_error(self):
        media = make_media(self.user, 'Before edit')
        media.genres.add(self.genre)
        detail = BookDetail.objects.create(media=media, author='Before author')

        with patch('catalog.models.BookDetail.save', side_effect=RuntimeError('test rollback')):
            with self.assertRaises(RuntimeError):
                self.client.post(
                    reverse('catalog:edit', args=[media.pk]),
                    self.payload('After edit', 'After author'),
                )

        media.refresh_from_db()
        detail.refresh_from_db()
        self.assertEqual(media.title, 'Before edit')
        self.assertEqual(detail.author, 'Before author')
        self.assertEqual(list(media.genres.all()), [self.genre])
