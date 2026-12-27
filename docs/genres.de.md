# Genre-Katalog

English version: [genres.md](genres.md)

Die kuratierte Genre-Liste liegt in `catalog/management/commands/seed_genres.py`.
Import auf dem Server:

```bash
python manage.py seed_genres
```

Das Command ist idempotent und unterstützt bis zu drei Hierarchieebenen.
Zusätzliche Genres lassen sich in der Weboberfläche unter "Genres verwalten" anlegen.

Grundlage: IMDb-Genreliste (Film/Serie), BISAC-Buchhandelskategorien (Literatur)
und etablierte Musik-/Spielgenres. Es werden nur etablierte Genre-Bezeichnungen
verwendet, keine erfundenen Kategorien.

In der Medien-Erfassung werden die Vorschläge nach Medientyp gefiltert:
Bücher sehen Belletristik, Sachbuch, Kinder- und Jugendbuch, Lyrik, Drama und
Comic/Manga; Filme nur "Film und Serie" usw. Die Suche zeigt den vollen Pfad,
z.B. "Belletristik → Science Fiction → Steampunk".

## Aktuelle Liste

- **Belletristik**
  - Roman
  - Krimi: Historischer Krimi, Nordic Noir, Cozy Mystery, Hardboiled, Whodunit, Police Procedural
  - Thriller: Psychothriller, Politthriller, Mysterythriller, Technothriller
  - Fantasy: Epic Fantasy, Urban Fantasy, Romantasy, Dark Fantasy
  - Science Fiction: Space Opera, Cyberpunk, Steampunk, Postapokalypse
  - Horror: Gothic, Splatter, Cosmic Horror, Psychological Horror
  - Liebesroman: Historical Romance, Contemporary Romance, Romantic Suspense
  - Historischer Roman, Abenteuer, Satire, Dystopie, Kurzgeschichten
  - Märchen und Sagen: Märchen, Sagen, Legenden, Fabeln, Mythen
- **Sachbuch**
  - Biografie, Geschichte, Politik, Philosophie, Essays, Ratgeber, Reise, Kochbuch, Kunst, True Crime
  - Wissenschaft: Naturwissenschaft, Geisteswissenschaft, Sozialwissenschaft, Technik, Populärwissenschaft
- **Kinder- und Jugendbuch**
  - Bilderbuch
  - Kinderbuch: Vorlesebuch, Erstleserbuch
  - Jugendbuch: Jugendfantasy, Coming-of-Age, Dystopische Jugendliteratur
- **Lyrik**
  - Sonett, Haiku, Epos, Ballade, Freie Verse, Slam Poetry
- **Drama**
  - Tragödie, Komödie, Tragikomödie
- **Comic und Manga**
  - Comic: Superhelden, Frankobelgischer Comic, Underground, Independent Comic, Webcomic
  - Manga: Shōnen, Shōjo, Seinen, Josei, Kodomo
  - Graphic Novel
- **Film und Serie**
  - Action, Abenteuer, Krimi, Dokumentarfilm, Drama, Familie, Fantasy, Film Noir, Historie, Musical, Mystery, Romantik, Science Fiction, Sport, Thriller, Kriegsfilm, Western, Biografie
  - Animation: Anime, Zeichentrick, Stop-Motion, Computeranimation
  - Komödie: Romantic Comedy, Slapstick, Screwball Comedy, Schwarze Komödie, Parodie
  - Horror: Slasher, Found Footage, Supernatural, Zombie, Monster, Psychologischer Horror
- **Musik**
  - Rock: Classic Rock, Hard Rock, Alternative, Indie, Progressive Rock, Punk Rock
  - Pop: Synthpop, K-Pop, Dance-Pop, Schlager
  - Jazz: Swing, Bebop, Cool Jazz, Free Jazz, Fusion
  - Klassik: Barock, Wiener Klassik, Romantik, Zeitgenössische Musik
  - Hip-Hop: Old School, Trap, Conscious Hip-Hop, Gangsta Rap, Drill
  - Elektronisch: Techno, House, Ambient, Drum and Bass, Trance, Dubstep
  - Metal: Heavy Metal, Thrash Metal, Death Metal, Black Metal, Power Metal, Symphonic Metal
  - Folk: Folk Rock, Singer-Songwriter, Volksmusik, Contemporary Folk
  - Blues: Delta Blues, Chicago Blues, Electric Blues, Blues Rock
  - Soul und Funk: Motown, Northern Soul, Southern Soul, P-Funk
  - Country: Honky Tonk, Outlaw Country, Country Rock, Bluegrass
  - Punk: Hardcore Punk, Pop-Punk, Crust Punk, Anarcho-Punk
  - Reggae: Dub, Dancehall, Roots Reggae, Lovers Rock
  - Soundtrack: Filmmusik, Videospielmusik
- **Rollenspiel**
  - Fantasy: High Fantasy, Low Fantasy, Sword & Sorcery, Dark Fantasy
  - Science Fiction: Space Opera, Cyberpunk, Solarpunk
  - Horror
  - Historisch: Antike, Mittelalter, Zweiter Weltkrieg
  - Superhelden, Postapokalypse, Mystery und Investigation
- **Brettspiel**
  - Strategie, Kooperativ, Deckbuilding, Worker Placement, Legacy, Party, Kennerspiel, Familienspiel, Solo
- **Videospiel**
  - Action: Shooter, Beat 'em up, Hack and Slash, Fighting, Battle Royale
  - Adventure: Point-and-Click, Visual Novel, Textadventure, Walking Simulator
  - Rollenspiel: JRPG, Roguelike, Action-RPG, MMORPG, Tactical RPG
  - Strategie: 4X, Tower Defense, Echtzeitstrategie, Rundenstrategie
  - Simulation: Aufbausimulation, Lebenssimulation, Fahrsimulation, Flugsimulation
  - Plattformer: 2D-Plattformer, 3D-Plattformer, Precision Platformer
  - Puzzle: Match-3, Logikrätsel, Physics Puzzle
  - Sports: Fußball, Basketball, Eishockey, Racing
  - Horror: Survival Horror, Psychologischer Horror, Action Horror
