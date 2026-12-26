# Genre-Katalog

Die kuratierte Genre-Liste liegt in `catalog/management/commands/seed_genres.py`.
Import auf dem Server:

```bash
python manage.py seed_genres
```

Das Command ist idempotent und unterstützt bis zu drei Hierarchieebenen.
Zusätzliche Genres lassen sich in der Weboberfläche unter "Genres verwalten" anlegen.

Grundlage: IMDb-Genreliste (Film/Serie) und übliche Buchhandelskategorien (Literatur),
für Musik, Rollenspiel, Brettspiel und Videospiel entsprechend ergänzt.

## Aktuelle Liste

- **Belletristik**
  - Roman
  - Krimi: Historischer Krimi, Nordic Noir, Cozy Mystery
  - Thriller: Psychothriller, Politthriller
  - Fantasy: Epic Fantasy, Urban Fantasy, Romantasy, Dark Fantasy
  - Science Fiction: Space Opera, Cyberpunk, Steampunk, Postapokalypse
  - Horror: Gothic, Splatter
  - Liebesroman
  - Historischer Roman
  - Abenteuer
  - Satire
  - Dystopie
  - Märchen und Sagen
  - Kurzgeschichten
- **Sachbuch**
  - Biografie, Geschichte, Politik, Philosophie, Ratgeber, Reise, Kochbuch, Kunst, True Crime
  - Wissenschaft: Populärwissenschaft
- **Kinder- und Jugendbuch**
  - Bilderbuch
  - Kinderbuch: Vorlesebuch, Erstleserbuch
  - Jugendbuch: Jugendfantasy, Coming-of-Age, Dystopische Jugendliteratur
- **Lyrik und Drama**
  - Lyrik, Theater, Essay
- **Comic und Manga**
  - Comic: Superhelden, Frankobelgischer Comic, Underground
  - Manga: Shōnen, Shōjo, Seinen, Josei, Kodomo
  - Graphic Novel
- **Film und Serie**
  - Action, Abenteuer, Krimi, Dokumentarfilm, Drama, Familie, Fantasy, Film Noir, Historie, Musical, Mystery, Romantik, Science Fiction, Sport, Thriller, Kriegsfilm, Western, Biografie
  - Animation: Anime
  - Komödie: Romantic Comedy, Slapstick
  - Horror: Slasher
- **Musik**
  - Rock: Classic Rock, Hard Rock, Alternative, Indie, Progressive Rock, Punk Rock
  - Pop: Synthpop, K-Pop
  - Jazz: Swing, Bebop, Free Jazz
  - Klassik: Barock, Wiener Klassik, Romantik, Zeitgenössische Musik
  - Hip-Hop: Old School, Trap
  - Elektronisch: Techno, House, Ambient, Drum and Bass, Trance, Dubstep
  - Metal: Heavy Metal, Thrash Metal, Death Metal, Black Metal, Power Metal, Symphonic Metal
  - Folk, Blues, Soul und Funk, Country, Reggae
  - Punk: Hardcore Punk
  - Soundtrack: Filmmusik, Videospielmusik
- **Rollenspiel**
  - Fantasy: High Fantasy, Dark Fantasy
  - Science Fiction: Space Opera, Cyberpunk
  - Horror
  - Historisch: Antike, Mittelalter, Zweiter Weltkrieg
  - Superhelden, Postapokalypse, Mystery und Investigation
- **Brettspiel**
  - Strategie, Kooperativ, Deckbuilding, Worker Placement, Legacy, Party, Kennerspiel, Familienspiel, Solo
- **Videospiel**
  - Action: Shooter, Beat 'em up
  - Adventure: Point-and-Click, Visual Novel
  - Rollenspiel: JRPG, Roguelike
  - Strategie: 4X, Tower Defense
  - Simulation: Aufbausimulation, Lebenssimulation
  - Plattformer, Puzzle, Sports
  - Horror: Survival Horror
