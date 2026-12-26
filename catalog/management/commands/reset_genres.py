from django.core.management.base import BaseCommand
from catalog.models import Genre
from catalog.management.commands.seed_genres import GENRES, _create


class Command(BaseCommand):
    help = ('Löscht ALLE Genres und baut die kuratierte Liste neu auf. '
            'Genre-Zuordnungen an Medien gehen dabei verloren.')

    def add_arguments(self, parser):
        parser.add_argument(
            '--noinput', action='store_true',
            help='Ohne Rückfrage löschen (für Skripte).'
        )

    def handle(self, *args, **options):
        if not options['noinput']:
            confirm = input(
                'Wirklich ALLE Genres löschen? '
                'Genre-Zuordnungen an Medien gehen verloren. (yes/no): '
            )
            if confirm != 'yes':
                self.stdout.write('Abgebrochen.')
                return

        old_count = Genre.objects.count()
        Genre.objects.all().delete()

        created = 0
        for name, children in GENRES:
            created += _create(name, None, children)

        self.stdout.write(self.style.SUCCESS(
            f'{old_count} alte Genres gelöscht, {created} neu angelegt.'
        ))
