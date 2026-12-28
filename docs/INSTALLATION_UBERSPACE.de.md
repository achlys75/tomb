# Installation auf Uberspace

English version: [INSTALLATION_UBERSPACE.md](INSTALLATION_UBERSPACE.md)

## Voraussetzungen

- Uberspace Account in Version 8 und SSH-Zugang
- Python 3.11 oder neuer
- PostgreSQL-Datenbank und Datenbankbenutzer
- Gettext mit `msgfmt` für `compilemessages`
- Bei Updates: ein sauberer Git-Arbeitsbaum auf dem vorgesehenen Branch

## Neuinstallation mit dem Installationsskript

Das Skript ist für ein neues, leeres App-Verzeichnis gedacht. Es klont das
Repository, erstellt `venv` im App-Verzeichnis, schreibt `~/.tomb.conf` und
eine neue `.env` mit `DEBUG=False` und einem zufälligen Secret Key. Es löscht
keine vorhandene Installation und konfiguriert keinen supervisord-Service.

Zuerst die PostgreSQL-Datenbank nach den Uberspace-Anleitungen anlegen. Danach:

```bash
curl -fsSL https://raw.githubusercontent.com/achlys75/tomb/main/scripts/install.sh -o "$HOME/tomb-install.sh"
bash "$HOME/tomb-install.sh"
```

Der Standardinterpreter ist `python3.14`. Bei Bedarf vor dem Aufruf setzen:

```bash
PYTHON_BIN=python3.12 bash "$HOME/tomb-install.sh"
```

Für einen Testbranch können `GIT_BRANCH` und die passende Raw-URL verwendet
werden. Produktiv sollte `main` verwendet werden.

Die weiteren Schritte gibt das Skript aus. Datenbank-Zugangsdaten stehen in
`.env`, nicht in `~/.tomb.conf`.

## Manuelle Installation oder vorhandene Installation

### 1. Repository und virtuelle Umgebung

```bash
git clone https://github.com/achlys75/tomb.git ~/tomb
cd ~/tomb
python3.14 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
```

### 2. PostgreSQL-Datenbank

```bash
uberspace tool postgresql database add "${USER}_tomb"
uberspace tool postgresql database list
```

Zusätzliche Datenbanken müssen mit dem Uberspace-Benutzernamen beginnen. Die
Standarddatenbank und der Standardbenutzer heißen jeweils wie der Account. Das
zugehörige PostgreSQL-Passwort steht in `~/.pgpass`. Die tatsächlich verwendeten
Namen und das Passwort in die folgende Konfiguration übernehmen.

### 3. Umgebung konfigurieren

```bash
cp .env.example .env
chmod 600 .env
python -c "import secrets; print(secrets.token_urlsafe(50))"
```

Den ausgegebenen Schlüssel als `DJANGO_SECRET_KEY` in `.env` eintragen. Der
Schlüssel ist Pflicht, es gibt keinen unsicheren Fallback. Mindestens setzen:

```bash
DEBUG=False
DJANGO_SECRET_KEY=<ausgegebener-schluessel>
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,deinedomain.uberspace.de
CSRF_TRUSTED_ORIGINS=https://deinedomain.uberspace.de
TOMB_LANGUAGE=de

DB_NAME=<deinuser>_tomb
DB_USER=<deinuser>
DB_PASSWORD=<dein-db-passwort>
DB_HOST=localhost
DB_PORT=5432
```

`TOMB_LANGUAGE` legt die Standardsprache auf `de` oder `en` fest. Nutzer können
die Sprache in der Oberfläche umschalten.

Für HTTPS sind sichere Session- und CSRF-Cookies vorgesehen. `SECURE_SSL_REDIRECT`,
`SECURE_PROXY_SSL_HEADER` und `SECURE_HSTS_SECONDS` erst aktivieren, nachdem das
Verhalten des Uberspace-Web-Backends mit `X-Forwarded-Proto` geprüft wurde.
Eine falsche Proxy-Konfiguration kann zu Redirect-Schleifen oder fehlendem HSTS
führen. Die HTTPS-Weiterleitung kann stattdessen am Webserver erfolgen.

### 4. Update-Konfiguration erstellen

Für `scripts/update.sh` wird `~/.tomb.conf` benötigt:

```bash
cat > "$HOME/.tomb.conf" <<'EOF'
APP_DIR="$HOME/tomb"
VENV_DIR="$HOME/tomb/venv"
GIT_BRANCH="main"
DB_NAME="<deinuser>_tomb"
DB_USER="<deinuser>"
DB_HOST="localhost"
DB_PORT="5432"
PORT="8001"
PID_FILE="$HOME/tomb/gunicorn.pid"
BACKUP_DIR="$HOME/backups/tomb"
SUPERVISORD_PROGRAM=""
EOF
chmod 600 "$HOME/.tomb.conf"
```

`DB_PASSWORD` gehört weiterhin nur in `.env`. Bei supervisord den tatsächlichen
Programmnamen eintragen und `PID_FILE` kann entfallen. Die Rechte der Datei
mit `chmod 600 ~/.tomb.conf` einschränken.

### 5. Datenbank und statische Dateien initialisieren

```bash
cd ~/tomb
source venv/bin/activate
python manage.py check
python manage.py migrate
python manage.py migrate --check
python manage.py compilemessages
python manage.py seed_genres
python manage.py createsuperuser
python manage.py collectstatic --noinput
```

`seed_genres` ergänzt die kuratierte Liste. `reset_genres` ist dagegen destruktiv:
es löscht alle Genres und ihre Medienzuordnungen und sollte nur nach einem
Backup und ausdrücklicher Bestätigung verwendet werden.

### 6. Gunicorn starten

Für eine manuelle Installation mit PID-Datei:

```bash
cd ~/tomb
source venv/bin/activate
gunicorn tomb.wsgi:application --bind 0.0.0.0:8001 --daemon --pid "$HOME/tomb/gunicorn.pid"
```

Alternativ einen vorhandenen supervisord-Service verwenden. Das Installationsskript
erzeugt keine supervisord-Konfiguration.

### 7. Web-Backend konfigurieren und prüfen

```bash
uberspace web backend add deinedomain.uberspace.de/ port 8001
uberspace web backend list
curl --noproxy '*' -i http://127.0.0.1:8001/accounts/login/
```

Erwartet wird HTTP 200. Danach https://deinedomain.uberspace.de im Browser öffnen.

## Updates

Ab Version 0.1.3:

```bash
cd ~/tomb
bash scripts/update.sh
```

Für ein bestimmtes Release kann der erwartete Tag zusätzlich geprüft werden:

```bash
TARGET_TAG=v0.1.3 bash ~/tomb/scripts/update.sh
```

Beim ersten Update auf 0.1.3 das neue Skript direkt aus dem Release herunterladen,
damit nicht das alte Update-Verfahren verwendet wird:

```bash
curl -fsSL https://raw.githubusercontent.com/achlys75/tomb/v0.1.3/scripts/update.sh -o /tmp/tomb-update.sh
TARGET_TAG=v0.1.3 bash /tmp/tomb-update.sh
```

Für das Backup wird `pg_dump` mit der Option `--exclude-extension` benötigt.
Diese Option ist ab PostgreSQL 17 verfügbar. Auf Uberspace 8 die vom Manual
bereitgestellte Version verwenden; das Manual nennt derzeit PostgreSQL 18.
Das Skript prüft die Option vor dem Git Fetch und bricht mit einer verständlichen
Meldung ab, wenn sie fehlt. Die installierte Version zeigt `pg_dump --version`.

Das Skript führt folgende kontrollierte Schritte aus:

1. Branch, sauberer Arbeitsbaum, venv, Anwendungsprozess und `pg_dump`-Fähigkeit
   prüfen.
2. Änderungen von Git holen, ohne lokale Änderungen zu stashen.
3. Das öffentliche Datenbankschema mit allen konfigurierten Verbindungsparametern
   nach `~/backups/tomb/` sichern und gzip-Integrität, Inhalt und Dump-Endmarkierung prüfen.
4. Ausschließlich einen Fast-Forward-Pull ausführen und optional den exakten Tag prüfen.
5. Requirements nur bei Änderungen installieren.
6. `DEBUG=False`, PostgreSQL, Django-Checks, Migrationskonsistenz und Datenintegrität
   vor der Migration prüfen.
7. Erst nach ausdrücklicher Eingabe von `yes` migrieren, Übersetzungen und statische
   Dateien erzeugen und den eingetragenen supervisord-Service oder genau die PID aus
   `PID_FILE` neu laden.
8. Den lokalen Login-Endpunkt prüfen. Es gibt kein `pkill` und keinen automatischen Rollback.

Bei einem Abbruch stoppen, die Fehlermeldung und den genannten Backup-Pfad notieren.
Vor einem weiteren Eingriff den Ist-Zustand von Git, Datenbank und Anwendungsprozess prüfen.

## Backup-Wiederherstellung

Das Update-Backup enthält nur das `public`-Schema einschließlich der
`django_migrations`-Tabelle. Es enthält keine `.env`, keine virtuelle Umgebung,
keine hochgeladenen Medien und keinen vollständigen Server-Backup.

Auf Uberspace sind die automatisch installierten PostGIS-Objekte gemäß der
dortigen Backup-Anleitung vom Dump ausgenommen. Die Zieldatenbank muss diese
Erweiterungen daher bereits enthalten. Das Backup ist für die Wiederherstellung
auf einem passenden Uberspace-System vorgesehen, nicht als vollständiger Dump für
einen beliebigen leeren Datenbankserver.

Die SQL-Datei enthält durch `pg_dump --clean --if-exists` auch Löschanweisungen.
Eine Wiederherstellung ist deshalb destruktiv und nur mit passendem Quellcode-Stand
durchzuführen:

1. Anwendung kontrollieren stoppen.
2. Backup und Ziel-Datenbank eindeutig prüfen.
3. Den zur Sicherung passenden früheren Git-Tag auschecken und dessen Requirements installieren.
4. Die SQL-Datei mit `ON_ERROR_STOP=1` und den vollständigen DB-Parametern einspielen.
5. Migrationsstand, Anwendungsstart und Login prüfen.

Beispiel für Schritt 4 nach dem Laden der Konfiguration:

```bash
gunzip -c <backup-datei> | psql -v ON_ERROR_STOP=1 \
  --dbname="$DB_NAME" --host="${DB_HOST:-localhost}" \
  --port="${DB_PORT:-5432}" --username="$DB_USER"
```

Vor der ersten produktiven Verwendung von 0.1.3 müssen Update und Wiederherstellung
auf einem PostgreSQL-Testsystem mit einer Kopie der Daten geübt werden.

## Releases

```bash
bash ~/tomb/scripts/release.sh v0.1.3
```

Die Version wird explizit angegeben. Stabile Releases verwenden `vMAJOR.MINOR.PATCH`.
Testversionen verwenden eine ungerade Patchnummer und ein Beta-Suffix, zum Beispiel
`v0.2.1-beta.1`, und müssen auf GitHub als Pre-Release markiert werden.

Vor dem Release müssen der Pull Request gemergt, `main` aktualisiert und die Abnahme
abgeschlossen sein. Das Skript erstellt und pusht einen annotierten Tag. Das GitHub-Release
wird anschließend im Webinterface aus diesem Tag erzeugt.

## Troubleshooting

### 400 Bad Request

- `DJANGO_ALLOWED_HOSTS` in `.env` prüfen.
- Der externe Hostname muss in der Liste stehen.

### 403 CSRF Failed

- `CSRF_TRUSTED_ORIGINS` muss `https://deinedomain.uberspace.de` enthalten.
- Bei aktivierten Secure Cookies HTTPS und Proxy-Header prüfen.

### Port bereits belegt

- Mit `lsof -i :8001` prüfen und gegebenenfalls einen anderen Port konfigurieren.
- Das Update-Skript beendet keine fremden Prozesse.

### Gunicorn lauscht nicht auf 0.0.0.0

- Uberspace-Web-Backends erfordern `0.0.0.0` oder `::`.
- Der lokale Health Check gegen `127.0.0.1` funktioniert auch bei einer Bindung an `0.0.0.0`.

### Update bricht vor dem Pull ab

- Die Meldung betrifft meist einen unsauberen Arbeitsbaum, ein fehlendes venv,
  eine fehlende PID-Datei oder einen nicht laufenden Prozess.
- Lokale Änderungen nicht automatisch stashen oder überschreiben.

## Quellen

- [Uberspace 8: PostgreSQL, Zugangsdaten und Dumps](https://u8manual.uberspace.de/database_postgresql/)
- [Uberspace 8: Web-Backends](https://u8manual.uberspace.de/web_backends/)
- [Uberspace 8: Python und virtuelle Umgebungen](https://u8manual.uberspace.de/lang_python/)

## Genre-Grundliste

Siehe [genres.de.md](genres.de.md). Import mit `python manage.py seed_genres`.
