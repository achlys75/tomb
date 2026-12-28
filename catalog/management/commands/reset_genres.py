from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils.translation import gettext as _

from catalog.models import Genre
from catalog.management.commands.seed_genres import GENRES, _create


class Command(BaseCommand):
    help = _(
        'Deletes ALL genres and rebuilds the curated list atomically. '
        'Media genre assignments are lost.'
    )

    def add_arguments(self, parser):
        parser.add_argument(
            '--noinput', action='store_true',
            help=_('Delete without confirmation (for scripts).')
        )

    def handle(self, *args, **options):
        if not options['noinput']:
            confirm = input(_(
                'Really delete ALL genres? '
                'Media genre assignments will be lost. (yes/no): '
            ))
            if confirm != 'yes':
                self.stdout.write(_('Cancelled.'))
                return

        with transaction.atomic():
            old_count = Genre.objects.count()

            # PROTECT prevents parent deletion while children still exist.
            # Delete current leaves until only a cyclic remainder could remain.
            while Genre.objects.exists():
                leaves = Genre.objects.filter(subgenres__isnull=True)
                if not leaves.exists():
                    raise CommandError(_(
                        'The genre hierarchy contains a cycle. '
                        'Resolve it with check_integrity before resetting genres.'
                    ))
                leaves.delete()

            created = 0
            for name, children in GENRES:
                created += _create(name, None, children)

        self.stdout.write(self.style.SUCCESS(
            _('%(old_count)d old genres deleted, %(created)d created.') % {
                'old_count': old_count,
                'created': created,
            }
        ))
