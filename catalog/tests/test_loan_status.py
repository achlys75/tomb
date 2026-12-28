from datetime import date
from io import StringIO
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.management import call_command
from django.core.management.base import CommandError
from django.db import IntegrityError, transaction
from django.test import TestCase, TransactionTestCase

from catalog.models import Media, MediaLoan, MediaType


def make_loan(media, status, return_date=None):
    return MediaLoan(
        media=media,
        borrower_name='Borrower',
        loan_date=date(2026, 1, 10),
        status=status,
        return_date=return_date,
    )


class LoanStatusValidationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='loan-status-user')
        self.media = Media.objects.create(
            title='Loan status medium',
            media_type=MediaType.BUCH,
            owner=self.user,
        )

    def test_returned_status_requires_return_date(self):
        with self.assertRaises(ValidationError):
            make_loan(self.media, 'returned').save()

    def test_active_statuses_reject_return_date(self):
        for status in ('out', 'overdue'):
            with self.subTest(status=status):
                with self.assertRaises(ValidationError):
                    make_loan(
                        self.media,
                        status,
                        return_date=date(2026, 1, 12),
                    ).save()

    def test_valid_status_combinations_are_accepted(self):
        returned = make_loan(
            self.media,
            'returned',
            return_date=date(2026, 1, 12),
        )
        returned.save()
        overdue = make_loan(self.media, 'overdue')
        overdue.save()
        self.assertIsNotNone(returned.pk)
        self.assertIsNotNone(overdue.pk)

    def test_integrity_command_reports_status_mismatch(self):
        invalid = make_loan(self.media, 'returned')
        invalid.pk = 987654
        output = StringIO()
        with patch(
            'catalog.management.commands.check_integrity.MediaLoan.objects.all'
        ) as all_loans:
            all_loans.return_value.order_by.return_value = [invalid]
            with self.assertRaises(CommandError):
                call_command('check_integrity', stdout=output)
        self.assertIn('status is returned but return_date is missing', output.getvalue())


class LoanStatusDatabaseConstraintTests(TransactionTestCase):
    def setUp(self):
        self.user = User.objects.create_user(username='loan-constraint-user')
        self.media = Media.objects.create(
            title='Loan constraint medium',
            media_type=MediaType.BUCH,
            owner=self.user,
        )

    def assert_integrity_error(self, loan):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                MediaLoan.objects.bulk_create([loan])

    def test_returned_without_date_is_rejected_by_database(self):
        self.assert_integrity_error(make_loan(self.media, 'returned'))

    def test_active_status_with_date_is_rejected_by_database(self):
        for status in ('out', 'overdue'):
            with self.subTest(status=status):
                self.assert_integrity_error(
                    make_loan(
                        self.media,
                        status,
                        return_date=date(2026, 1, 12),
                    )
                )
