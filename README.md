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
- English and German user interface

## Tech Stack

- Backend: Django 5.0
- Frontend: Django Templates + HTMX + Tailwind CSS + Alpine.js
- Database: PostgreSQL
- Hosting: Uberspace v8

## Installation and Updates

See [docs/INSTALLATION.md](docs/INSTALLATION.md) for a general setup and [docs/INSTALLATION_UBERSPACE.md](docs/INSTALLATION_UBERSPACE.md) for Uberspace, including updates and releases. German versions are available as INSTALLATION.de.md and INSTALLATION_UBERSPACE.de.md.
For a fresh Uberspace installation, `scripts/install.sh` prepares the application and configuration. Existing installations use `scripts/update.sh` for updates; see the installation guide for the required configuration and backup restore procedure.

## Roadmap and Versioning

See [docs/ROADMAP.md](docs/ROADMAP.md) for the public roadmap and versioning plan through 1.0.0. The German version is available at [docs/ROADMAP.de.md](docs/ROADMAP.de.md).

## Genre Catalog

The curated genre list is documented in [docs/genres.md](docs/genres.md).
Import it with `python manage.py seed_genres` (idempotent).
Additional genres can be created in the web UI under "Manage genres".

## License

GPL-3.0
