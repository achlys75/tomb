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

The curated genre list is documented in [docs/genres.md](docs/genres.md).
Import it with `python manage.py seed_genres` (idempotent).
Additional genres can be created in the web UI under "Genres verwalten".

## License

GPL-3.0
