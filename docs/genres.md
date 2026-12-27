# Genre Catalog

German version: [genres.de.md](genres.de.md)

The curated genre list lives in `catalog/management/commands/seed_genres.py`.
Import it on the server:

```bash
python manage.py seed_genres
```

The command is idempotent and supports up to three hierarchy levels.
Additional custom genres can be created in the web UI under "Manage genres".
First select a root category. Then either keep the parent set to
"Directly in this category" or select an existing genre from that branch as
the parent. "New root category" creates an independent root. Category and
parent choices use the same translated, depth-first order as the genre overview.
Every new genre requires an English and a German name.

Based on the IMDb genre list (film/series), BISAC book categories (literature)
and established music and gaming genres. Only established genre names are used,
no invented categories.

Canonical names are stored in English in `Genre.name`. Language-specific display
names are stored globally in `GenreTranslation`. The active database translation
takes precedence, followed by the curated gettext fallback in
`locale/de/LC_MESSAGES/django.po` and finally the canonical name. The genre admin
provides an inline for maintaining translations of existing and custom genres.

Use the same canonical name across categories for the same concept and different
names for genuinely different concepts. For example, `Fiction → Historical` and
`Non-fiction → History` remain distinct. Branch-specific German translations are
stored per genre, so identical canonical names can still have natural German
labels in different contexts.

Migration `0006_english_genre_names` renamed existing curated genres using their
full hierarchy. Migration `0007_genre_translations_and_historical` adds database
translations, aligns Historical, Adventure, Romance and War, and adds Prehistoric
under Fiction, Film and Series, Roleplaying game, Video game and Non-fiction →
History. Custom paths remain unchanged. If old and new name variants both exist,
the migration preserves media assignments, translations and child genres while
merging the duplicate.

When cataloging media, suggestions are filtered by media type using stable English
root names. Search shows the translated full path, for example
"Fiction → Science Fiction → Steampunk" or "Belletristik → Science Fiction → Steampunk".
Lists are sorted hierarchically by the translated names with Unicode case folding
and diacritic-insensitive comparison.

## Current list

- **Fiction**: Novel, Crime, Thriller, Fantasy, Science Fiction, Horror, Romance, Historical, Adventure, Satire, Dystopia, Fairy Tales and Legends, Short Stories
  - Crime: Historical Crime, Nordic Noir, Cozy Mystery, Hardboiled, Whodunit, Police Procedural
  - Thriller: Psychological Thriller, Political Thriller, Mystery Thriller, Techno-Thriller
  - Fantasy: Epic Fantasy, Urban Fantasy, Romantasy, Dark Fantasy
  - Science Fiction: Space Opera, Cyberpunk, Steampunk, Post-Apocalyptic
  - Horror: Gothic, Splatter, Cosmic Horror, Psychological Horror
  - Romance: Historical Romance, Contemporary Romance, Romantic Suspense
  - Historical: Prehistoric
  - Fairy Tales and Legends: Fairy Tales, Sagas, Legends, Fables, Myths
- **Non-fiction**: Biography, History, Politics, Science, Philosophy, Essays, Guidebook, Travel, Cookbook, Art, True Crime
  - History: Prehistoric
  - Science: Natural Science, Humanities, Social Science, Technology, Popular Science
- **Children's and Young Adult Books**: Picture Book, Children's Book, Young Adult Book
  - Children's Book: Read-Aloud Book, Early Reader Book
  - Young Adult Book: Young Adult Fantasy, Coming-of-Age, Dystopian Young Adult Literature
- **Poetry**: Sonnet, Haiku, Epic, Ballad, Free Verse, Slam Poetry
- **Drama**: Tragedy, Comedy, Tragicomedy
- **Comics and Manga**: Comic, Manga, Graphic Novel
  - Comic: Superheroes, Franco-Belgian Comic, Underground, Independent Comic, Webcomic
  - Manga: Shōnen, Shōjo, Seinen, Josei, Kodomo
- **Film and Series**: Action, Adventure, Animation, Comedy, Crime, Documentary, Drama, Family, Fantasy, Film Noir, Historical, Horror, Musical, Mystery, Romance, Science Fiction, Sport, Thriller, War, Western, Biography
  - Animation: Anime, Cartoon, Stop-Motion, Computer Animation
  - Comedy: Romantic Comedy, Slapstick, Screwball Comedy, Black Comedy, Parody
  - Historical: Prehistoric
  - Horror: Slasher, Found Footage, Supernatural, Zombie, Monster, Psychological Horror
- **Music**: Rock, Pop, Jazz, Classical, Hip-Hop, Electronic, Metal, Folk, Blues, Soul and Funk, Country, Punk, Reggae, Soundtrack
  - Rock: Classic Rock, Hard Rock, Alternative, Indie, Progressive Rock, Punk Rock
  - Pop: Synthpop, K-Pop, Dance-Pop, Schlager
  - Jazz: Swing, Bebop, Cool Jazz, Free Jazz, Fusion
  - Classical: Baroque, Viennese Classical, Romantic Era, Contemporary Classical
  - Hip-Hop: Old School, Trap, Conscious Hip-Hop, Gangsta Rap, Drill
  - Electronic: Techno, House, Ambient, Drum and Bass, Trance, Dubstep
  - Metal: Heavy Metal, Thrash Metal, Death Metal, Black Metal, Power Metal, Symphonic Metal
  - Folk: Folk Rock, Singer-Songwriter, Folk Music, Contemporary Folk
  - Blues: Delta Blues, Chicago Blues, Electric Blues, Blues Rock
  - Soul and Funk: Motown, Northern Soul, Southern Soul, P-Funk
  - Country: Honky Tonk, Outlaw Country, Country Rock, Bluegrass
  - Punk: Hardcore Punk, Pop-Punk, Crust Punk, Anarcho-Punk
  - Reggae: Dub, Dancehall, Roots Reggae, Lovers Rock
  - Soundtrack: Film Music, Video Game Music
- **Roleplaying game**: Fantasy, Science Fiction, Horror, Historical, Superheroes, Post-Apocalyptic, Mystery and Investigation
  - Fantasy: High Fantasy, Low Fantasy, Sword & Sorcery, Dark Fantasy
  - Science Fiction: Space Opera, Cyberpunk, Solarpunk
  - Historical: Prehistoric, Antiquity, Middle Ages, World War II
- **Board game**: Strategy, Cooperative, Deckbuilding, Worker Placement, Legacy, Party, Enthusiast Game, Family Game, Solo
- **Video game**: Action, Adventure, Roleplaying game, Strategy, Simulation, Platformer, Puzzle, Sports, Horror, Historical
  - Historical: Prehistoric
  - Action: Shooter, Beat 'em up, Hack and Slash, Fighting, Battle Royale
  - Adventure: Point-and-Click, Visual Novel, Text Adventure, Walking Simulator
  - Roleplaying game: JRPG, Roguelike, Action-RPG, MMORPG, Tactical RPG
  - Strategy: 4X, Tower Defense, Real-Time Strategy, Turn-Based Strategy
  - Simulation: Construction Simulation, Life Simulation, Driving Simulation, Flight Simulation
  - Platformer: 2D Platformer, 3D Platformer, Precision Platformer
  - Puzzle: Match-3, Logic Puzzle, Physics Puzzle
  - Sports: Football, Basketball, Ice Hockey, Racing
  - Horror: Survival Horror, Psychological Horror, Action Horror
