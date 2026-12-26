from django.core.management.base import BaseCommand
from catalog.models import Genre

# Kuratierte Grundliste, basiert auf IMDb-Genres (Film/Serie) und
# ueblichen Buchhandelskategorien (Literatur). Deutsch, hierarchisch.
# Idempotent: vorhandene Genres werden nicht doppelt angelegt.

GENRES = {
    'Belletristik': [
        'Roman', 'Krimi', 'Thriller', 'Fantasy', 'Science Fiction',
        'Horror', 'Liebesroman', 'Historischer Roman', 'Abenteuer',
        'Satire', 'Dystopie', 'Mystery',
    ],
    'Sachbuch': [
        'Biografie', 'Geschichte', 'Politik', 'Wissenschaft',
        'Philosophie', 'Ratgeber', 'Reise', 'Kochbuch', 'Kunst',
    ],
    'Kinder- und Jugendbuch': [
        'Bilderbuch', 'Kinderbuch', 'Jugendbuch', 'Jugendfantasy',
    ],
    'Lyrik und Drama': [
        'Lyrik', 'Theater', 'Essay',
    ],
    'Comic und Manga': [
        'Comic', 'Manga', 'Graphic Novel',
    ],
    'Film und Serie': [
        'Action', 'Abenteuer', 'Animation', 'Komödie', 'Krimi',
        'Dokumentarfilm', 'Drama', 'Familie', 'Fantasy', 'Film Noir',
        'Historie', 'Horror', 'Musical', 'Mystery', 'Romantik',
        'Science Fiction', 'Sport', 'Thriller', 'Kriegsfilm', 'Western',
        'Biografie',
    ],
    'Musik': [
        'Rock', 'Pop', 'Jazz', 'Klassik', 'Hip-Hop', 'Elektronisch',
        'Metal', 'Folk', 'Blues', 'Soul und Funk', 'Country', 'Punk',
        'Reggae', 'Soundtrack',
    ],
    'Rollenspiel': [
        'Fantasy', 'Science Fiction', 'Horror', 'Historisch',
        'Superhelden', 'Postapokalypse', 'Mystery und Investigation',
    ],
    'Brettspiel': [
        'Strategie', 'Kooperativ', 'Deckbuilding', 'Worker Placement',
        'Legacy', 'Party', 'Kennerspiel', 'Familienspiel',
    ],
    'Videospiel': [
        'Action', 'Adventure', 'Rollenspiel', 'Strategie', 'Simulation',
        'Shooter', 'Plattformer', 'Puzzle', 'Roguelike', 'Sports',
    ],
}


class Command(BaseCommand):
    help = 'Legt eine kuratierte Grundliste von Genres an (idempotent).'

    def handle(self, *args, **options):
        created = 0
        for parent_name, children in GENRES.items():
            parent, was_created = Genre.objects.get_or_create(name=parent_name)
            if was_created:
                created += 1
            for child_name in children:
                _, was_created = Genre.objects.get_or_create(
                    name=child_name, parent=parent
                )
                if was_created:
                    created += 1
        self.stdout.write(self.style.SUCCESS(
            f'Fertig. {created} neue Genres angelegt.'
        ))
