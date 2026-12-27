from django.db import migrations


# Curated genre names are stored in English. Paths make the rename hierarchy-aware:
# identical German names can have different English names in different branches.
FORWARD_NAMES = {('Belletristik',): 'Fiction',
 ('Belletristik', 'Roman'): 'Novel',
 ('Belletristik', 'Krimi'): 'Crime',
 ('Belletristik', 'Krimi', 'Historischer Krimi'): 'Historical Crime',
 ('Belletristik', 'Thriller', 'Psychothriller'): 'Psychological Thriller',
 ('Belletristik', 'Thriller', 'Politthriller'): 'Political Thriller',
 ('Belletristik', 'Thriller', 'Mysterythriller'): 'Mystery Thriller',
 ('Belletristik', 'Thriller', 'Technothriller'): 'Techno-Thriller',
 ('Belletristik', 'Science Fiction', 'Postapokalypse'): 'Post-Apocalyptic',
 ('Belletristik', 'Liebesroman'): 'Romance Novel',
 ('Belletristik', 'Historischer Roman'): 'Historical Novel',
 ('Belletristik', 'Abenteuer'): 'Adventure Fiction',
 ('Belletristik', 'Dystopie'): 'Dystopia',
 ('Belletristik', 'Märchen und Sagen'): 'Fairy Tales and Legends',
 ('Belletristik', 'Märchen und Sagen', 'Märchen'): 'Fairy Tales',
 ('Belletristik', 'Märchen und Sagen', 'Sagen'): 'Sagas',
 ('Belletristik', 'Märchen und Sagen', 'Legenden'): 'Legends',
 ('Belletristik', 'Märchen und Sagen', 'Fabeln'): 'Fables',
 ('Belletristik', 'Märchen und Sagen', 'Mythen'): 'Myths',
 ('Belletristik', 'Kurzgeschichten'): 'Short Stories',
 ('Sachbuch',): 'Non-fiction',
 ('Sachbuch', 'Biografie'): 'Biography',
 ('Sachbuch', 'Geschichte'): 'History',
 ('Sachbuch', 'Politik'): 'Politics',
 ('Sachbuch', 'Wissenschaft'): 'Science',
 ('Sachbuch', 'Wissenschaft', 'Naturwissenschaft'): 'Natural Science',
 ('Sachbuch', 'Wissenschaft', 'Geisteswissenschaft'): 'Humanities',
 ('Sachbuch', 'Wissenschaft', 'Sozialwissenschaft'): 'Social Science',
 ('Sachbuch', 'Wissenschaft', 'Technik'): 'Technology',
 ('Sachbuch', 'Wissenschaft', 'Populärwissenschaft'): 'Popular Science',
 ('Sachbuch', 'Philosophie'): 'Philosophy',
 ('Sachbuch', 'Ratgeber'): 'Guidebook',
 ('Sachbuch', 'Reise'): 'Travel',
 ('Sachbuch', 'Kochbuch'): 'Cookbook',
 ('Sachbuch', 'Kunst'): 'Art',
 ('Kinder- und Jugendbuch',): "Children's and Young Adult Books",
 ('Kinder- und Jugendbuch', 'Bilderbuch'): 'Picture Book',
 ('Kinder- und Jugendbuch', 'Kinderbuch'): "Children's Book",
 ('Kinder- und Jugendbuch', 'Kinderbuch', 'Vorlesebuch'): 'Read-Aloud Book',
 ('Kinder- und Jugendbuch', 'Kinderbuch', 'Erstleserbuch'): 'Early Reader Book',
 ('Kinder- und Jugendbuch', 'Jugendbuch'): 'Young Adult Book',
 ('Kinder- und Jugendbuch', 'Jugendbuch', 'Jugendfantasy'): 'Young Adult Fantasy',
 ('Kinder- und Jugendbuch', 'Jugendbuch', 'Dystopische Jugendliteratur'): 'Dystopian Young Adult '
                                                                          'Literature',
 ('Lyrik',): 'Poetry',
 ('Lyrik', 'Sonett'): 'Sonnet',
 ('Lyrik', 'Epos'): 'Epic',
 ('Lyrik', 'Ballade'): 'Ballad',
 ('Lyrik', 'Freie Verse'): 'Free Verse',
 ('Drama', 'Tragödie'): 'Tragedy',
 ('Drama', 'Komödie'): 'Comedy',
 ('Drama', 'Tragikomödie'): 'Tragicomedy',
 ('Comic und Manga',): 'Comics and Manga',
 ('Comic und Manga', 'Comic', 'Superhelden'): 'Superheroes',
 ('Comic und Manga', 'Comic', 'Frankobelgischer Comic'): 'Franco-Belgian Comic',
 ('Film und Serie',): 'Film and Series',
 ('Film und Serie', 'Abenteuer'): 'Adventure Film',
 ('Film und Serie', 'Animation', 'Zeichentrick'): 'Cartoon',
 ('Film und Serie', 'Animation', 'Computeranimation'): 'Computer Animation',
 ('Film und Serie', 'Komödie'): 'Comedy',
 ('Film und Serie', 'Komödie', 'Schwarze Komödie'): 'Black Comedy',
 ('Film und Serie', 'Komödie', 'Parodie'): 'Parody',
 ('Film und Serie', 'Krimi'): 'Crime',
 ('Film und Serie', 'Dokumentarfilm'): 'Documentary',
 ('Film und Serie', 'Familie'): 'Family',
 ('Film und Serie', 'Historie'): 'Historical Film',
 ('Film und Serie', 'Horror', 'Psychologischer Horror'): 'Psychological Horror',
 ('Film und Serie', 'Romantik'): 'Romance',
 ('Film und Serie', 'Kriegsfilm'): 'War Film',
 ('Film und Serie', 'Biografie'): 'Biography',
 ('Musik',): 'Music',
 ('Musik', 'Klassik'): 'Classical',
 ('Musik', 'Klassik', 'Barock'): 'Baroque',
 ('Musik', 'Klassik', 'Wiener Klassik'): 'Viennese Classical',
 ('Musik', 'Klassik', 'Romantik'): 'Romantic Era',
 ('Musik', 'Klassik', 'Zeitgenössische Musik'): 'Contemporary Classical',
 ('Musik', 'Elektronisch'): 'Electronic',
 ('Musik', 'Folk', 'Volksmusik'): 'Folk Music',
 ('Musik', 'Soul und Funk'): 'Soul and Funk',
 ('Musik', 'Soundtrack', 'Filmmusik'): 'Film Music',
 ('Musik', 'Soundtrack', 'Videospielmusik'): 'Video Game Music',
 ('Rollenspiel',): 'Roleplaying game',
 ('Rollenspiel', 'Historisch'): 'Historical',
 ('Rollenspiel', 'Historisch', 'Antike'): 'Antiquity',
 ('Rollenspiel', 'Historisch', 'Mittelalter'): 'Middle Ages',
 ('Rollenspiel', 'Historisch', 'Zweiter Weltkrieg'): 'World War II',
 ('Rollenspiel', 'Superhelden'): 'Superheroes',
 ('Rollenspiel', 'Postapokalypse'): 'Post-Apocalyptic',
 ('Rollenspiel', 'Mystery und Investigation'): 'Mystery and Investigation',
 ('Brettspiel',): 'Board game',
 ('Brettspiel', 'Strategie'): 'Strategy',
 ('Brettspiel', 'Kooperativ'): 'Cooperative',
 ('Brettspiel', 'Kennerspiel'): 'Enthusiast Game',
 ('Brettspiel', 'Familienspiel'): 'Family Game',
 ('Videospiel',): 'Video game',
 ('Videospiel', 'Adventure', 'Textadventure'): 'Text Adventure',
 ('Videospiel', 'Rollenspiel'): 'Roleplaying game',
 ('Videospiel', 'Strategie'): 'Strategy',
 ('Videospiel', 'Strategie', 'Echtzeitstrategie'): 'Real-Time Strategy',
 ('Videospiel', 'Strategie', 'Rundenstrategie'): 'Turn-Based Strategy',
 ('Videospiel', 'Simulation', 'Aufbausimulation'): 'Construction Simulation',
 ('Videospiel', 'Simulation', 'Lebenssimulation'): 'Life Simulation',
 ('Videospiel', 'Simulation', 'Fahrsimulation'): 'Driving Simulation',
 ('Videospiel', 'Simulation', 'Flugsimulation'): 'Flight Simulation',
 ('Videospiel', 'Plattformer'): 'Platformer',
 ('Videospiel', 'Plattformer', '2D-Plattformer'): '2D Platformer',
 ('Videospiel', 'Plattformer', '3D-Plattformer'): '3D Platformer',
 ('Videospiel', 'Puzzle', 'Logikrätsel'): 'Logic Puzzle',
 ('Videospiel', 'Sports', 'Fußball'): 'Football',
 ('Videospiel', 'Sports', 'Eishockey'): 'Ice Hockey',
 ('Videospiel', 'Horror', 'Psychologischer Horror'): 'Psychological Horror'}

REVERSE_NAMES = {('Fiction',): 'Belletristik',
 ('Fiction', 'Novel'): 'Roman',
 ('Fiction', 'Crime'): 'Krimi',
 ('Fiction', 'Crime', 'Historical Crime'): 'Historischer Krimi',
 ('Fiction', 'Thriller', 'Psychological Thriller'): 'Psychothriller',
 ('Fiction', 'Thriller', 'Political Thriller'): 'Politthriller',
 ('Fiction', 'Thriller', 'Mystery Thriller'): 'Mysterythriller',
 ('Fiction', 'Thriller', 'Techno-Thriller'): 'Technothriller',
 ('Fiction', 'Science Fiction', 'Post-Apocalyptic'): 'Postapokalypse',
 ('Fiction', 'Romance Novel'): 'Liebesroman',
 ('Fiction', 'Historical Novel'): 'Historischer Roman',
 ('Fiction', 'Adventure Fiction'): 'Abenteuer',
 ('Fiction', 'Dystopia'): 'Dystopie',
 ('Fiction', 'Fairy Tales and Legends'): 'Märchen und Sagen',
 ('Fiction', 'Fairy Tales and Legends', 'Fairy Tales'): 'Märchen',
 ('Fiction', 'Fairy Tales and Legends', 'Sagas'): 'Sagen',
 ('Fiction', 'Fairy Tales and Legends', 'Legends'): 'Legenden',
 ('Fiction', 'Fairy Tales and Legends', 'Fables'): 'Fabeln',
 ('Fiction', 'Fairy Tales and Legends', 'Myths'): 'Mythen',
 ('Fiction', 'Short Stories'): 'Kurzgeschichten',
 ('Non-fiction',): 'Sachbuch',
 ('Non-fiction', 'Biography'): 'Biografie',
 ('Non-fiction', 'History'): 'Geschichte',
 ('Non-fiction', 'Politics'): 'Politik',
 ('Non-fiction', 'Science'): 'Wissenschaft',
 ('Non-fiction', 'Science', 'Natural Science'): 'Naturwissenschaft',
 ('Non-fiction', 'Science', 'Humanities'): 'Geisteswissenschaft',
 ('Non-fiction', 'Science', 'Social Science'): 'Sozialwissenschaft',
 ('Non-fiction', 'Science', 'Technology'): 'Technik',
 ('Non-fiction', 'Science', 'Popular Science'): 'Populärwissenschaft',
 ('Non-fiction', 'Philosophy'): 'Philosophie',
 ('Non-fiction', 'Guidebook'): 'Ratgeber',
 ('Non-fiction', 'Travel'): 'Reise',
 ('Non-fiction', 'Cookbook'): 'Kochbuch',
 ('Non-fiction', 'Art'): 'Kunst',
 ("Children's and Young Adult Books",): 'Kinder- und Jugendbuch',
 ("Children's and Young Adult Books", 'Picture Book'): 'Bilderbuch',
 ("Children's and Young Adult Books", "Children's Book"): 'Kinderbuch',
 ("Children's and Young Adult Books", "Children's Book", 'Read-Aloud Book'): 'Vorlesebuch',
 ("Children's and Young Adult Books", "Children's Book", 'Early Reader Book'): 'Erstleserbuch',
 ("Children's and Young Adult Books", 'Young Adult Book'): 'Jugendbuch',
 ("Children's and Young Adult Books", 'Young Adult Book', 'Young Adult Fantasy'): 'Jugendfantasy',
 ("Children's and Young Adult Books", 'Young Adult Book', 'Dystopian Young Adult Literature'): 'Dystopische '
                                                                                               'Jugendliteratur',
 ('Poetry',): 'Lyrik',
 ('Poetry', 'Sonnet'): 'Sonett',
 ('Poetry', 'Epic'): 'Epos',
 ('Poetry', 'Ballad'): 'Ballade',
 ('Poetry', 'Free Verse'): 'Freie Verse',
 ('Drama', 'Tragedy'): 'Tragödie',
 ('Drama', 'Comedy'): 'Komödie',
 ('Drama', 'Tragicomedy'): 'Tragikomödie',
 ('Comics and Manga',): 'Comic und Manga',
 ('Comics and Manga', 'Comic', 'Superheroes'): 'Superhelden',
 ('Comics and Manga', 'Comic', 'Franco-Belgian Comic'): 'Frankobelgischer Comic',
 ('Film and Series',): 'Film und Serie',
 ('Film and Series', 'Adventure Film'): 'Abenteuer',
 ('Film and Series', 'Animation', 'Cartoon'): 'Zeichentrick',
 ('Film and Series', 'Animation', 'Computer Animation'): 'Computeranimation',
 ('Film and Series', 'Comedy'): 'Komödie',
 ('Film and Series', 'Comedy', 'Black Comedy'): 'Schwarze Komödie',
 ('Film and Series', 'Comedy', 'Parody'): 'Parodie',
 ('Film and Series', 'Crime'): 'Krimi',
 ('Film and Series', 'Documentary'): 'Dokumentarfilm',
 ('Film and Series', 'Family'): 'Familie',
 ('Film and Series', 'Historical Film'): 'Historie',
 ('Film and Series', 'Horror', 'Psychological Horror'): 'Psychologischer Horror',
 ('Film and Series', 'Romance'): 'Romantik',
 ('Film and Series', 'War Film'): 'Kriegsfilm',
 ('Film and Series', 'Biography'): 'Biografie',
 ('Music',): 'Musik',
 ('Music', 'Classical'): 'Klassik',
 ('Music', 'Classical', 'Baroque'): 'Barock',
 ('Music', 'Classical', 'Viennese Classical'): 'Wiener Klassik',
 ('Music', 'Classical', 'Romantic Era'): 'Romantik',
 ('Music', 'Classical', 'Contemporary Classical'): 'Zeitgenössische Musik',
 ('Music', 'Electronic'): 'Elektronisch',
 ('Music', 'Folk', 'Folk Music'): 'Volksmusik',
 ('Music', 'Soul and Funk'): 'Soul und Funk',
 ('Music', 'Soundtrack', 'Film Music'): 'Filmmusik',
 ('Music', 'Soundtrack', 'Video Game Music'): 'Videospielmusik',
 ('Roleplaying game',): 'Rollenspiel',
 ('Roleplaying game', 'Historical'): 'Historisch',
 ('Roleplaying game', 'Historical', 'Antiquity'): 'Antike',
 ('Roleplaying game', 'Historical', 'Middle Ages'): 'Mittelalter',
 ('Roleplaying game', 'Historical', 'World War II'): 'Zweiter Weltkrieg',
 ('Roleplaying game', 'Superheroes'): 'Superhelden',
 ('Roleplaying game', 'Post-Apocalyptic'): 'Postapokalypse',
 ('Roleplaying game', 'Mystery and Investigation'): 'Mystery und Investigation',
 ('Board game',): 'Brettspiel',
 ('Board game', 'Strategy'): 'Strategie',
 ('Board game', 'Cooperative'): 'Kooperativ',
 ('Board game', 'Enthusiast Game'): 'Kennerspiel',
 ('Board game', 'Family Game'): 'Familienspiel',
 ('Video game',): 'Videospiel',
 ('Video game', 'Adventure', 'Text Adventure'): 'Textadventure',
 ('Video game', 'Roleplaying game'): 'Rollenspiel',
 ('Video game', 'Strategy'): 'Strategie',
 ('Video game', 'Strategy', 'Real-Time Strategy'): 'Echtzeitstrategie',
 ('Video game', 'Strategy', 'Turn-Based Strategy'): 'Rundenstrategie',
 ('Video game', 'Simulation', 'Construction Simulation'): 'Aufbausimulation',
 ('Video game', 'Simulation', 'Life Simulation'): 'Lebenssimulation',
 ('Video game', 'Simulation', 'Driving Simulation'): 'Fahrsimulation',
 ('Video game', 'Simulation', 'Flight Simulation'): 'Flugsimulation',
 ('Video game', 'Platformer'): 'Plattformer',
 ('Video game', 'Platformer', '2D Platformer'): '2D-Plattformer',
 ('Video game', 'Platformer', '3D Platformer'): '3D-Plattformer',
 ('Video game', 'Puzzle', 'Logic Puzzle'): 'Logikrätsel',
 ('Video game', 'Sports', 'Football'): 'Fußball',
 ('Video game', 'Sports', 'Ice Hockey'): 'Eishockey',
 ('Video game', 'Horror', 'Psychological Horror'): 'Psychologischer Horror'}


def _rename_genres(apps, name_map):
    Genre = apps.get_model('catalog', 'Genre')
    Media = apps.get_model('catalog', 'Media')
    through = Media.genres.through

    # Deepest paths first, so all lookups still use the old parent names.
    for path, new_name in sorted(name_map.items(), key=lambda item: len(item[0]), reverse=True):
        parent = None
        found = True
        for parent_name in path[:-1]:
            parent = Genre.objects.filter(parent=parent, name=parent_name).first()
            if parent is None:
                found = False
                break
        if not found:
            continue

        obj = Genre.objects.filter(parent=parent, name=path[-1]).first()
        if obj is None or obj.name == new_name:
            continue

        duplicate = Genre.objects.filter(parent=parent, name=new_name).exclude(pk=obj.pk).first()
        if duplicate is not None:
            # Preserve media assignments and descendants if both name variants exist.
            for link in through.objects.filter(genre_id=obj.pk):
                through.objects.get_or_create(media_id=link.media_id, genre_id=duplicate.pk)
            through.objects.filter(genre_id=obj.pk).delete()
            Genre.objects.filter(parent=obj).update(parent=duplicate)
            obj.delete()
        else:
            obj.name = new_name
            obj.save(update_fields=['name'])


def forwards(apps, schema_editor):
    _rename_genres(apps, FORWARD_NAMES)


def backwards(apps, schema_editor):
    _rename_genres(apps, REVERSE_NAMES)


class Migration(migrations.Migration):
    dependencies = [
        ('catalog', '0005_internationalize_model_labels'),
    ]

    operations = [
        migrations.RunPython(forwards, backwards),
    ]
