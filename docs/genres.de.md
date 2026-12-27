# Genre-Katalog

English version: [genres.md](genres.md)

Die kuratierte Genre-Liste liegt in `catalog/management/commands/seed_genres.py`.
Import auf dem Server:

```bash
python manage.py seed_genres
```

Das Command ist idempotent und unterstützt bis zu drei Hierarchieebenen.
Zusätzliche eigene Genres lassen sich in der Weboberfläche unter "Genres verwalten" anlegen.
Wähle zuerst eine Hauptkategorie. Danach bleibt der Parent entweder auf
"Direkt in dieser Kategorie" gesetzt, oder du wählst ein vorhandenes Genre aus
diesem Zweig als Parent. "Neue Hauptkategorie" legt eine eigenständige Wurzel an.
Kategorie- und Parent-Auswahl verwenden dieselbe übersetzte hierarchische
Sortierung wie die Genreübersicht.

Grundlage: IMDb-Genreliste (Film/Serie), BISAC-Buchhandelskategorien (Literatur)
und etablierte Musik-/Spielgenres. Es werden nur etablierte Genre-Bezeichnungen
verwendet, keine erfundenen Kategorien.

Die kuratierten Namen werden auf Englisch gespeichert und bei der Anzeige mit
gettext übersetzt. Die deutschen Übersetzungen werden manuell in
`locale/de/LC_MESSAGES/django.po` gepflegt, weil `makemessages` dynamische
Datenbankwerte nicht extrahieren kann. Eigene Namen ohne Katalogeintrag erscheinen
wie eingegeben. Ein eigener Name, der exakt einem kuratierten `msgid` entspricht,
verwendet ebenfalls dessen Übersetzung.

Migration `0006_english_genre_names` benennt vorhandene kuratierte Genres anhand
ihres vollständigen Hierarchiepfads um. Eigene Pfade bleiben unverändert.
Falls beide Sprachvarianten eines kuratierten Namens bereits existieren, bleiben
bei der Zusammenführung Medien-Zuordnungen und Untergenres erhalten.

Bei der Medien-Erfassung werden die Vorschläge anhand stabiler englischer
Wurzelnamen nach Medientyp gefiltert. Die Suche zeigt den übersetzten vollen Pfad,
z.B. "Belletristik → Science Fiction → Steampunk". Listen werden hierarchisch
nach den übersetzten Namen mit Unicode-Case-Folding und diakritikaunabhängigem
Vergleich sortiert.

## Aktuelle Liste

- **Belletristik**: Roman, Krimi, Thriller, Fantasy, Science Fiction, Horror, Liebesroman, Historischer Roman, Abenteuer, Satire, Dystopie, Märchen und Sagen, Kurzgeschichten
  - Krimi: Historischer Krimi, Nordic Noir, Cozy Mystery, Hardboiled, Whodunit, Police Procedural
  - Thriller: Psychothriller, Politthriller, Mysterythriller, Technothriller
  - Fantasy: Epic Fantasy, Urban Fantasy, Romantasy, Dark Fantasy
  - Science Fiction: Space Opera, Cyberpunk, Steampunk, Postapokalypse
  - Horror: Gothic, Splatter, Cosmic Horror, Psychologischer Horror
  - Liebesroman: Historical Romance, Contemporary Romance, Romantic Suspense
  - Märchen und Sagen: Märchen, Sagen, Legenden, Fabeln, Mythen
- **Sachbuch**: Biografie, Geschichte, Politik, Wissenschaft, Philosophie, Essays, Ratgeber, Reise, Kochbuch, Kunst, True Crime
  - Wissenschaft: Naturwissenschaft, Geisteswissenschaft, Sozialwissenschaft, Technik, Populärwissenschaft
- **Kinder- und Jugendbuch**: Bilderbuch, Kinderbuch, Jugendbuch
  - Kinderbuch: Vorlesebuch, Erstleserbuch
  - Jugendbuch: Jugendfantasy, Coming-of-Age, Dystopische Jugendliteratur
- **Lyrik**: Sonett, Haiku, Epos, Ballade, Freie Verse, Slam Poetry
- **Drama**: Tragödie, Komödie, Tragikomödie
- **Comic und Manga**: Comic, Manga, Graphic Novel
  - Comic: Superhelden, Frankobelgischer Comic, Underground, Independent Comic, Webcomic
  - Manga: Shōnen, Shōjo, Seinen, Josei, Kodomo
- **Film und Serie**: Action, Abenteuer, Animation, Komödie, Krimi, Dokumentarfilm, Drama, Familie, Fantasy, Film Noir, Historie, Horror, Musical, Mystery, Romantik, Science Fiction, Sport, Thriller, Kriegsfilm, Western, Biografie
  - Animation: Anime, Zeichentrick, Stop-Motion, Computeranimation
  - Komödie: Romantic Comedy, Slapstick, Screwball Comedy, Schwarze Komödie, Parodie
  - Horror: Slasher, Found Footage, Supernatural, Zombie, Monster, Psychologischer Horror
- **Musik**: Rock, Pop, Jazz, Klassik, Hip-Hop, Elektronisch, Metal, Folk, Blues, Soul und Funk, Country, Punk, Reggae, Soundtrack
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
- **Rollenspiel**: Fantasy, Science Fiction, Horror, Historisch, Superhelden, Postapokalypse, Mystery und Investigation
  - Fantasy: High Fantasy, Low Fantasy, Sword & Sorcery, Dark Fantasy
  - Science Fiction: Space Opera, Cyberpunk, Solarpunk
  - Historisch: Antike, Mittelalter, Zweiter Weltkrieg
- **Brettspiel**: Strategie, Kooperativ, Deckbuilding, Worker Placement, Legacy, Party, Kennerspiel, Familienspiel, Solo
- **Videospiel**: Action, Adventure, Rollenspiel, Strategie, Simulation, Plattformer, Puzzle, Sports, Horror
  - Action: Shooter, Beat 'em up, Hack and Slash, Fighting, Battle Royale
  - Adventure: Point-and-Click, Visual Novel, Textadventure, Walking Simulator
  - Rollenspiel: JRPG, Roguelike, Action-RPG, MMORPG, Tactical RPG
  - Strategie: 4X, Tower Defense, Echtzeitstrategie, Rundenstrategie
  - Simulation: Aufbausimulation, Lebenssimulation, Fahrsimulation, Flugsimulation
  - Plattformer: 2D-Plattformer, 3D-Plattformer, Precision Platformer
  - Puzzle: Match-3, Logikrätsel, Physics Puzzle
  - Sports: Fußball, Basketball, Eishockey, Racing
  - Horror: Survival Horror, Psychologischer Horror, Action Horror
