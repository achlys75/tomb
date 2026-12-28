from datetime import date
from unittest import skipIf
from unittest.mock import patch

from django.conf import settings
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import connection
from django.db.models.deletion import ProtectedError
from django.test import TestCase
from django.urls import reverse

from catalog.models import BookDetail, Genre, Media, MediaType


class GenreFilterTemplateTests(TestCase):
    def test_selected_values_are_copied_before_filtering(self):
        template = (
            settings.BASE_DIR / 'templates' / 'catalog' / 'media_form.html'
        ).read_text(encoding='utf-8')
        self.assertIn('const selected = [...genreTs.getValue()];', template)


class MediaEditRoundTripTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='media-editor')
        self.client.force_login(self.user)
        self.genre = Genre.objects.create(name='Round-trip root')
        self.media = Media.objects.create(
            title='Before edit',
            media_type=MediaType.BUCH,
            owner=self.user,
            purchase_date=date(2026, 1, 2),
        )
        self.media.genres.add(self.genre)
        self.detail = BookDetail.objects.create(
            media=self.media,
            author='Before author',
            read_date=date(2026, 2, 3),
        )

    def payload(self, **overrides):
        data = {
            'title': 'After edit',
            'media_type': MediaType.BUCH,
            'genres': [str(self.genre.pk)],
            'currency': 'EUR',
            'is_physical': 'on',
            'purchase_date': '2026-01-02',
            'author': 'After author',
            'read_date': '2026-02-03',
            'pages': '123',
        }
        data.update(overrides)
        return data

    def test_successful_edit_preserves_genres_and_dates(self):
        response = self.client.post(
            reverse('catalog:edit', args=[self.media.pk]),
            self.payload(),
        )
        self.assertEqual(response.status_code, 302)
        self.media.refresh_from_db()
        self.detail.refresh_from_db()
        self.assertEqual(list(self.media.genres.all()), [self.genre])
        self.assertEqual(self.media.purchase_date, date(2026, 1, 2))
        self.assertEqual(self.detail.read_date, date(2026, 2, 3))
        self.assertEqual(self.detail.author, 'After author')
        self.assertEqual(self.detail.pages, 123)

    def test_type_change_preserves_genres(self):
        response = self.client.post(
            reverse('catalog:edit', args=[self.media.pk]),
            self.payload(media_type=MediaType.FILM),
        )
        self.assertEqual(response.status_code, 302)
        self.media.refresh_from_db()
        self.assertEqual(self.media.media_type, MediaType.FILM)
        self.assertEqual(list(self.media.genres.all()), [self.genre])


class GenreHierarchyTests(TestCase):
    def setUp(self):
        self.root = Genre.objects.create(name='Hierarchy root')
        self.child = Genre.objects.create(
            name='Hierarchy child',
            parent=self.root,
        )

    def test_self_parent_is_rejected(self):
        self.root.parent = self.root
        with self.assertRaises(ValidationError):
            self.root.save()

    def test_indirect_cycle_is_rejected(self):
        self.root.parent = self.child
        with self.assertRaises(ValidationError):
            self.root.save()

    def test_parent_delete_is_protected(self):
        with self.assertRaises(ProtectedError):
            self.root.delete()

    @skipIf(
        connection.vendor == 'postgresql',
        'The PostgreSQL trigger prevents creating this invalid fixture.',
    )
    def test_integrity_command_reports_existing_cycle(self):
        Genre.objects.filter(pk=self.root.pk).update(parent_id=self.child.pk)
        with self.assertRaises(CommandError) as raised:
            call_command('check_integrity')
        self.assertIn('cycle', str(raised.exception))


class GenrePermissionAndDeletionTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='genre-user')
        self.staff = User.objects.create_user(
            username='genre-staff',
            is_staff=True,
        )
        self.root = Genre.objects.create(name='Deletion root')
        self.child = Genre.objects.create(
            name='Deletion child',
            parent=self.root,
        )

    def test_normal_user_cannot_create_genres(self):
        self.client.force_login(self.user)
        response = self.client.post(reverse('catalog:genre_create'), {})
        self.assertEqual(response.status_code, 403)

    def test_normal_user_cannot_delete_genres(self):
        self.client.force_login(self.user)
        response = self.client.post(
            reverse('catalog:genre_delete', args=[self.child.pk]),
        )
        self.assertEqual(response.status_code, 403)
        self.assertTrue(Genre.objects.filter(pk=self.child.pk).exists())

    def test_staff_delete_with_children_is_controlled(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('catalog:genre_delete', args=[self.root.pk]),
        )
        self.assertEqual(response.status_code, 409)
        self.assertTrue(Genre.objects.filter(pk=self.root.pk).exists())
        self.assertTrue(Genre.objects.filter(pk=self.child.pk).exists())

    def test_staff_can_delete_leaf(self):
        self.client.force_login(self.staff)
        response = self.client.post(
            reverse('catalog:genre_delete', args=[self.child.pk]),
        )
        self.assertEqual(response.status_code, 302)
        self.assertFalse(Genre.objects.filter(pk=self.child.pk).exists())
        self.assertTrue(Genre.objects.filter(pk=self.root.pk).exists())


class ResetGenresTests(TestCase):
    def setUp(self):
        self.root = Genre.objects.create(name='Reset root')
        self.child = Genre.objects.create(
            name='Reset child',
            parent=self.root,
        )

    def test_reset_deletes_leaves_before_parents(self):
        call_command('reset_genres', noinput=True)
        self.assertFalse(Genre.objects.filter(pk=self.root.pk).exists())
        self.assertFalse(Genre.objects.filter(pk=self.child.pk).exists())
        self.assertGreater(Genre.objects.count(), 0)

    def test_reset_rolls_back_everything_on_error(self):
        with patch(
            'catalog.management.commands.reset_genres._create',
            side_effect=RuntimeError('test rollback'),
        ):
            with self.assertRaises(RuntimeError):
                call_command('reset_genres', noinput=True)
        self.assertTrue(Genre.objects.filter(pk=self.root.pk).exists())
        self.assertTrue(Genre.objects.filter(pk=self.child.pk).exists())
