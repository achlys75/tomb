![TOMB Logo](logo.png)

# Tipareth Omnium Mediorum Bibliotheca (TOMB)

Comprehensive open-source media database built with Django.

## Features

- Universal media cataloguing (RPGs, books, films, music, board games, video games)
- Hierarchical genres with curated seed list
- Items and box sets (physical/digital manifestations, nested contents)
- Franchise/Universe linking with autocomplete
- Condition tracking with curated choices and damage notes
- DRM tracking for digital media
- Usage tracking (played, read, watched)
- Loan management with returns
- External references and sync (RPGGeek, BoardGameGeek, Discogs)
- Multi-user support
- Responsive web interface with HTMX and Tailwind CSS

## Tech Stack

- Backend: Django 5.0
- Frontend: Django Templates + HTMX + Tailwind CSS + Alpine.js
- Database: PostgreSQL
- Hosting: Uberspace v8

## Installation and Updates

See `scripts/install.sh` for initial setup and `scripts/update.sh` for updates.
Configuration is stored in `~/.tomb.conf` on the server.

## Genre Catalog

The curated genre list lives in `catalog/management/commands/seed_genres.py`.
Import it with:

```bash
python manage.py seed_genres
```

The command is idempotent and supports up to three hierarchy levels.
Additional genres can be created in the web UI under "Genres verwalten".

### Current list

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

## License

GPL-3.0
