from django.core.management.base import BaseCommand
from catalog.models import Genre

# Kuratierte Genre-Liste, basiert auf IMDb-Genres (Film/Serie) und
# ueblichen Buchhandelskategorien (Literatur). Deutsch, hierarchisch,
# bis zu drei Ebenen. Idempotent: vorhandene Genres werden nicht doppelt angelegt.
# Struktur: (Name, [(Kind, [(Enkel, [])])])

GENRES = [
    ('Belletristik', [
        ('Roman', []),
        ('Krimi', [
            ('Historischer Krimi', []),
            ('Nordic Noir', []),
            ('Cozy Mystery', []),
        ]),
        ('Thriller', [
            ('Psychothriller', []),
            ('Politthriller', []),
        ]),
        ('Fantasy', [
            ('Epic Fantasy', []),
            ('Urban Fantasy', []),
            ('Romantasy', []),
            ('Dark Fantasy', []),
        ]),
        ('Science Fiction', [
            ('Space Opera', []),
            ('Cyberpunk', []),
            ('Steampunk', []),
            ('Postapokalypse', []),
        ]),
        ('Horror', [
            ('Gothic', []),
            ('Splatter', []),
        ]),
        ('Liebesroman', []),
        ('Historischer Roman', []),
        ('Abenteuer', []),
        ('Satire', []),
        ('Dystopie', []),
        ('Märchen und Sagen', []),
        ('Kurzgeschichten', []),
    ]),
    ('Sachbuch', [
        ('Biografie', []),
        ('Geschichte', []),
        ('Politik', []),
        ('Wissenschaft', [
            ('Populärwissenschaft', []),
        ]),
        ('Philosophie', []),
        ('Ratgeber', []),
        ('Reise', []),
        ('Kochbuch', []),
        ('Kunst', []),
        ('True Crime', []),
    ]),
    ('Kinder- und Jugendbuch', [
        ('Bilderbuch', []),
        ('Kinderbuch', [
            ('Vorlesebuch', []),
            ('Erstleserbuch', []),
        ]),
        ('Jugendbuch', [
            ('Jugendfantasy', []),
            ('Coming-of-Age', []),
            ('Dystopische Jugendliteratur', []),
        ]),
    ]),
    ('Lyrik und Drama', [
        ('Lyrik', []),
        ('Theater', []),
        ('Essay', []),
    ]),
    ('Comic und Manga', [
        ('Comic', [
            ('Superhelden', []),
            ('Frankobelgischer Comic', []),
            ('Underground', []),
        ]),
        ('Manga', [
            ('Shōnen', []),
            ('Shōjo', []),
            ('Seinen', []),
            ('Josei', []),
            ('Kodomo', []),
        ]),
        ('Graphic Novel', []),
    ]),
    ('Film und Serie', [
        ('Action', []),
        ('Abenteuer', []),
        ('Animation', [
            ('Anime', []),
        ]),
        ('Komödie', [
            ('Romantic Comedy', []),
            ('Slapstick', []),
        ]),
        ('Krimi', []),
        ('Dokumentarfilm', []),
        ('Drama', []),
        ('Familie', []),
        ('Fantasy', []),
        ('Film Noir', []),
        ('Historie', []),
        ('Horror', [
            ('Slasher', []),
        ]),
        ('Musical', []),
        ('Mystery', []),
        ('Romantik', []),
        ('Science Fiction', []),
        ('Sport', []),
        ('Thriller', []),
        ('Kriegsfilm', []),
        ('Western', []),
        ('Biografie', []),
    ]),
    ('Musik', [
        ('Rock', [
            ('Classic Rock', []),
            ('Hard Rock', []),
            ('Alternative', []),
            ('Indie', []),
            ('Progressive Rock', []),
            ('Punk Rock', []),
        ]),
        ('Pop', [
            ('Synthpop', []),
            ('K-Pop', []),
        ]),
        ('Jazz', [
            ('Swing', []),
            ('Bebop', []),
            ('Free Jazz', []),
        ]),
        ('Klassik', [
            ('Barock', []),
            ('Wiener Klassik', []),
            ('Romantik', []),
            ('Zeitgenössische Musik', []),
        ]),
        ('Hip-Hop', [
            ('Old School', []),
            ('Trap', []),
        ]),
        ('Elektronisch', [
            ('Techno', []),
            ('House', []),
            ('Ambient', []),
            ('Drum and Bass', []),
            ('Trance', []),
            ('Dubstep', []),
        ]),
        ('Metal', [
            ('Heavy Metal', []),
            ('Thrash Metal', []),
            ('Death Metal', []),
            ('Black Metal', []),
            ('Power Metal', []),
            ('Symphonic Metal', []),
        ]),
        ('Folk', []),
        ('Blues', []),
        ('Soul und Funk', []),
        ('Country', []),
        ('Punk', [
            ('Hardcore Punk', []),
        ]),
        ('Reggae', []),
        ('Soundtrack', [
            ('Filmmusik', []),
            ('Videospielmusik', []),
        ]),
    ]),
    ('Rollenspiel', [
        ('Fantasy', [
            ('High Fantasy', []),
            ('Dark Fantasy', []),
        ]),
        ('Science Fiction', [
            ('Space Opera', []),
            ('Cyberpunk', []),
        ]),
        ('Horror', []),
        ('Historisch', [
            ('Antike', []),
            ('Mittelalter', []),
            ('Zweiter Weltkrieg', []),
        ]),
        ('Superhelden', []),
        ('Postapokalypse', []),
        ('Mystery und Investigation', []),
    ]),
    ('Brettspiel', [
        ('Strategie', []),
        ('Kooperativ', []),
        ('Deckbuilding', []),
        ('Worker Placement', []),
        ('Legacy', []),
        ('Party', []),
        ('Kennerspiel', []),
        ('Familienspiel', []),
        ('Solo', []),
    ]),
    ('Videospiel', [
        ('Action', [
            ('Shooter', []),
            ("Beat 'em up", []),
        ]),
        ('Adventure', [
            ('Point-and-Click', []),
            ('Visual Novel', []),
        ]),
        ('Rollenspiel', [
            ('JRPG', []),
            ('Roguelike', []),
        ]),
        ('Strategie', [
            ('4X', []),
            ('Tower Defense', []),
        ]),
        ('Simulation', [
            ('Aufbausimulation', []),
            ('Lebenssimulation', []),
        ]),
        ('Plattformer', []),
        ('Puzzle', []),
        ('Sports', []),
        ('Horror', [
            ('Survival Horror', []),
        ]),
    ]),
]


def _create(name, parent, children):
    obj, created = Genre.objects.get_or_create(name=name, parent=parent)
    count = 1 if created else 0
    for child_name, grandchildren in children:
        count += _create(child_name, obj, grandchildren)
    return count


class Command(BaseCommand):
    help = 'Legt die kuratierte Genre-Grundliste an (idempotent, bis zu drei Ebenen).'

    def handle(self, *args, **options):
        created = 0
        for name, children in GENRES:
            created += _create(name, None, children)
        self.stdout.write(self.style.SUCCESS(
            f'Fertig. {created} neue Genres angelegt.'
        ))
