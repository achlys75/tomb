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
eine neue `.env` mit `DEBUG=False` und einem zufälligen Secret Key. Für den
Standarddienst `tomb.service` legt es eine systemd-Benutzerdienstdatei an.
Vorhandene Installationen und Dienstdateien überschreibt es nicht. Der Dienst
wird erst nach den ausgegebenen Initialisierungsschritten aktiviert.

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
python -m pip check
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
SYSTEMD_SERVICE="tomb.service"
SUPERVISORD_PROGRAM=""
EOF
chmod 600 "$HOME/.tomb.conf"
```

`DB_PASSWORD` gehört weiterhin nur in `.env`. Für Uberspace 8 den tatsächlichen
Namen des systemd-Benutzerdienstes in `SYSTEMD_SERVICE` eintragen. Für eine
manuelle PID-Installation beide Dienstnamen leer lassen. Nur für alte
supervisord-Installationen `SUPERVISORD_PROGRAM` setzen und `SYSTEMD_SERVICE`
leer lassen. Niemals beide Dienstnamen gleichzeitig setzen. Die Rechte der
Datei mit `chmod 600 ~/.tomb.conf` einschränken.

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

Nach den Initialisierungsschritten den vom Installationsskript vorbereiteten
systemd-Benutzerdienst laden und starten:

```bash
systemctl --user daemon-reload
systemctl --user enable --now tomb.service
systemctl --user status tomb.service
```

Bei einer manuellen Installation ohne bereits erzeugte Dienstdatei den Dienst
stattdessen nach der Uberspace-Anleitung anlegen. Dieser Befehl startet und
aktiviert ihn ebenfalls:

```bash
uberspace service add tomb \
  "$HOME/tomb/venv/bin/python -m gunicorn tomb.wsgi:application --bind 0.0.0.0:8001 --workers 2" \
  --workdir "$HOME/tomb" \
  --directive Environment=PYTHONNOUSERSITE=1 \
  --directive Environment=PYTHONPATH= \
  --directive Environment=GUNICORN_CMD_ARGS= \
  --directive Environment=VIRTUAL_ENV="$HOME/tomb/venv" \
  --directive UnsetEnvironment=PYTHONHOME \
  --directive UnsetEnvironment=PYTHONUSERBASE \
  --directive Restart=always --directive RestartSec=5
```

Für eine Installation ohne systemd stattdessen Gunicorn mit PID-Datei starten:

```bash
cd "$HOME/tomb"
source venv/bin/activate
unset PYTHONPATH PYTHONUSERBASE GUNICORN_CMD_ARGS PYTHONHOME
export PYTHONNOUSERSITE=1
mkdir -p "$HOME/.local/share/tomb"
nohup "$HOME/tomb/venv/bin/python" -m gunicorn tomb.wsgi:application \
  --bind 0.0.0.0:8001 --workers 2 --pid "$HOME/tomb/gunicorn.pid" \
  >> "$HOME/.local/share/tomb/gunicorn.log" 2>&1 &
```

Der Start erfolgt bewusst über den Python-Interpreter der aktivierten venv und
`-m gunicorn`. Das direkte Ausführen von `venv/bin/gunicorn`, die Skriptform
`venv/bin/python venv/bin/gunicorn` und `--daemon` werden vom Update abgelehnt.
`PYTHONNOUSERSITE=1` muss für den Master und jeden Worker in der Prozessumgebung
sichtbar sein. `PYTHONPATH`, `--pythonpath` und `GUNICORN_CMD_ARGS` dürfen fehlen
oder leer sein. Gesetzte Werte unterliegen den unten beschriebenen Allowlist-,
Kanonisierungs- und Parsing-Regeln. Externe, relative und tatsächliche
user-site-Paketpfade sind unzulässig, `PYTHONHOME` darf nicht gesetzt sein. Bei
einer Bestandsinstallation die Dienst- oder Startkonfiguration vor dem Update
entsprechend anpassen und den Dienst kontrolliert neu starten.

Uberspace 8 verwendet systemd-Benutzerdienste, nicht supervisord. Alte
supervisord-Konfigurationen werden nur noch vom Update-Skript als Altfall
unterstützt.

### 7. Web-Backend konfigurieren und prüfen

```bash
uberspace web backend add deinedomain.uberspace.de/ port 8001
uberspace web backend list
curl --noproxy '*' -i http://127.0.0.1:8001/readiness/
```

Erwartet werden HTTP 200 und `{"status": "ok"}`. Der Endpunkt führt `SELECT 1`
auf der konfigurierten Datenbank aus und meldet einen Datenbankausfall mit
HTTP 503. Alle Antworten einschließlich HTTP 405 enthalten
`Cache-Control: no-store`. Der Endpunkt ist von der HTTPS-Weiterleitung
ausgenommen, damit der lokale Check auch mit `SECURE_SSL_REDIRECT=True`
funktioniert. Danach
https://deinedomain.uberspace.de im Browser öffnen.

## Updates

Für ein stabiles Release den annotierten Tag ausdrücklich angeben:

```bash
cd ~/tomb
TARGET_TAG=v0.1.4 bash scripts/update.sh
```

Beim ersten Update auf 0.1.4 das neue Skript direkt aus dem Release herunterladen,
damit nicht das alte Update-Verfahren verwendet wird:

```bash
curl -fsSL https://raw.githubusercontent.com/achlys75/tomb/v0.1.4/scripts/update.sh -o /tmp/tomb-update.sh
TARGET_TAG=v0.1.4 bash /tmp/tomb-update.sh
```

Ohne `TARGET_TAG` ist der aktuelle Head von `origin/$GIT_BRANCH` das Ziel. Für
produktive Releases wird die Tag-Angabe empfohlen. Ist der Branch nach dem Tag
weiter fortgeschritten, bleibt mit `TARGET_TAG` trotzdem genau der aufgelöste
Tag-Commit das Ziel.

Für das Backup wird `pg_dump` mit `--exclude-extension` benötigt. Die
Extension-Option ist ab PostgreSQL 17 verfügbar. Auf Uberspace 8 die vom Manual
bereitgestellte Version verwenden; das Manual nennt derzeit PostgreSQL 18. Das
Skript prüft diese Option vor dem Git Fetch. Die installierte Version zeigt
`pg_dump --version`.

`pg_dump` erzeugt standardmäßig einen konsistenten Snapshot, auch während die
Datenbank verwendet wird. Die Option `--single-transaction` gehört nicht zu
`pg_dump`, sondern wird separat beim Restore mit `psql` verwendet. Grundlage ist
die [PostgreSQL-18-Dokumentation zu `pg_dump`](https://www.postgresql.org/docs/18/app-pgdump.html).

Das Skript führt folgende kontrollierte Schritte aus:

1. Branch, sauberer Arbeitsbaum, venv, Anwendungsprozess und `pg_dump`-Fähigkeit
   prüfen. Vor `git fetch` werden die Prozessidentität und die Python-Umgebung
   des laufenden Gunicorn-Masters mit der aktivierten `VENV_DIR` abgeglichen.
   Das gilt für PID-, systemd- und supervisord-Betrieb. Zulässig ist ausschließlich
   `venv/bin/python -m gunicorn tomb.wsgi:application` mit Optionen erst nach
   der App. Erlaubt sind ausschließlich `--bind`, `--workers`, `--threads`,
   `--worker-class` (`sync` oder `gthread`), `--worker-connections`, `--backlog`,
   `--max-requests`, `--max-requests-jitter`, `--timeout`, `--graceful-timeout`,
   `--keep-alive`, `--limit-request-line`, `--limit-request-fields`,
   `--limit-request-field_size`, `--log-level`, `--pid`, `--pythonpath`,
   `--access-logfile` und `--error-logfile`, jeweils mit genau einem Wert und
   den im Skript festgelegten Wertebereichen. Helper-Skripte, Skript- und
   Shebangstarts, `--daemon`, `--config`, `--chdir`, unbekannte Optionen und
   Zusatzargumente werden abgelehnt. argv0 muss per
   Pfad und inode als `venv/bin/python` nachweisbar sein. Jeder Worker-Kindprozess
   durchläuft dieselben Identitäts-, Interpreter- und Umgebungsprüfungen wie der
   Master. Bei abweichendem Interpreter oder `VIRTUAL_ENV`, fehlendem
   `PYTHONNOUSERSITE=1`, unzulässigen Werten in `PYTHONPATH` oder
   `GUNICORN_CMD_ARGS`, gesetztem `PYTHONHOME`, `PYTHONSAFEPATH` oder
   `PYTHONPLATLIBDIR`, doppelten sicherheitsrelevanten Umgebungsvariablen,
   user-lokalen Paketpfaden, `ps`-Fehlern, leerer Prozessumgebung, fehlendem
   `PATH`/`HOME` oder nicht eindeutiger `/proc`-Prüfung bricht das Skript vor
   Fetch, Backup, Merge und Neustart ab.
   Die Schreibweise `--limit-request-field_size` mit Underscore zwischen
   `field` und `size` ist absichtlich und entspricht dem Gunicorn-Parser.
   Als `site-packages` akzeptiert das Skript ausschließlich Pfade, die
   `venv/bin/python` selbst meldet. Über diese Pfade muss genau ein
   reguläres Gunicorn-Paket ohne konkurrierende Moduldatei nachweisbar sein.
   Zusätzlich prüft das Skript sämtliche automatischen `sys.path`-Bestandteile
   einschließlich `pythonXY.zip`, Standardbibliothek, `lib-dynload` und durch
   `.pth`-Dateien ergänzter Pfade. Der validierte Prozess-CWD und `PYTHONPATH`
   werden in ihrer realen Reihenfolge rekonstruiert. Genau eine reguläre
   `pyvenv.cfg` muss `include-system-site-packages = false` eindeutig setzen;
   fehlende, doppelte, nicht reguläre oder abweichende Konfiguration bricht ab.
   Mit `-I -S`, `io.open_code`, `site.makepath` und `PathFinder.find_spec`
   ermittelt das Skript die
   Loader-Herkunft je Pfad und für die gesamte Suchreihenfolge, ohne Gunicorn
   oder Customization-Module auszuführen. `.pth`-Dateien werden nur lesend
   verarbeitet. Reine Pfadzeilen sind nur im validierten App-Baum oder in einem
   der beiden vertrauten venv-Bäume zulässig. Ausführbare Importzeilen, nicht
   reguläre oder nicht UTF-8-kodierte `.pth`-Dateien, externe Pfade sowie
   sichtbare `sitecustomize`- und `usercustomize`-Specs brechen fail-closed ab.
   Pfade werden kanonisiert und dedupliziert. Jeder fremde Gunicorn-Kandidat und
   jede abweichende Gesamtherkunft bricht vor Fetch und Neustart ab.
   Ein Generationstoken aus Boot-ID und numerischer Prozessstartzeit wird
   ebenfalls vor Fetch erfasst. `flock` verhindert ein zweites gleichzeitiges
   Update.
2. Mit `git fetch` Remote-Referenzen und Tags aktualisieren. Einen angegebenen
   annotierten Tag vor allen weiteren Änderungen auf einen Commit auflösen und
   seine Zugehörigkeit zum Ziel-Branch prüfen.
3. Die Fast-Forward-Ahnenschaft vom aktuellen Head zum exakten Ziel-Commit
   prüfen. Bei falschem Tag, abweichender Version oder fehlender Ahnenschaft
   bricht das Skript vor Backup, Merge, Paketinstallation und Prozessänderung ab.
4. Nach der ersten Eingabe von `yes` einen Fingerprint des Migrationsstands
   erzeugen und das öffentliche Datenbankschema anhand des konsistenten
   `pg_dump`-Snapshots nach
   `~/backups/tomb/` sichern. Dabei werden unbekannte angewendete
   Migrationen abgelehnt. Für die Annahme, dass Code und Datenbank
   zusammenpassen, müssen außerdem alle im Code bekannten Migrationen
   angewendet sein und `migrate --check` erfolgreich sein. `migrate --check`
   allein reicht nicht, weil Django unbekannte angewendete Einträge ignoriert.
   Ein mehrdeutiger Stand bricht vor einem neuen Backup ab; eine vorhandene
   Zustandsdatei bleibt dabei erhalten. gzip-Integrität, Inhalt und
   Dump-Endmarkierung werden geprüft. Eine Sidecar-Datei `.meta` speichert
   Quell-Commit, Ziel-Commit, Tag, Zeitpunkt und den Migrations-Fingerprint.
5. Mit `git merge --ff-only "$TARGET_COMMIT"` ausschließlich den geprüften Commit
   übernehmen. Es gibt kein `git pull` und kein automatisches Stashen.
6. Bei jedem Lauf die Requirements installieren und mit `pip check` prüfen. Ein
   Wiederanlauf repariert damit auch eine zuvor abgebrochene Paketinstallation.
7. `DEBUG=False`, PostgreSQL, Django-Checks, Migrationskonsistenz und
   Datenintegrität prüfen. Erst nach der zweiten Eingabe von `yes` migrieren,
   Übersetzungen und statische Dateien erzeugen.
8. Den konfigurierten systemd-Benutzerdienst neu starten. Ältere
   supervisord- und PID-Installationen bleiben als explizit konfigurierte
   Altfälle unterstützt. Vor dem Neustart muss die erfasste Prozessgeneration
   noch stimmen. Nach dem Neustart oder HUP folgen bis zu zehn Laufzeitprüfungen
   im Abstand von einer Sekunde. Bei systemd und supervisord wird die Dienst-PID
   in jedem Versuch neu gelesen. Identität, Python-Umgebung und Generation
   müssen im selben Versuch passen. Die Generation wird nach der Identitäts-
   und Umgebungsprüfung erneut gelesen. Bei einem Wechsel folgt ein neuer
   Versuch, niemals ein Erfolg mit veraltetem Token. Die Akzeptanzkriterien
   werden nicht gelockert. Nach systemd- und supervisord-Neustarts muss die
   Generation neu sein, nach HUP dagegen unverändert bleiben. Eine numerisch
   wiederverwendete
   PID wird dadurch erkannt. Nach zehn fehlgeschlagenen Versuchen laufen die
   ursprünglichen Prüfungen ununterdrückt und brechen mit dem konkreten Fehler
   fail-closed ab. Die späteren Readiness-Nachprüfungen bleiben zusätzlich
   bestehen. Nur nach HUP werden vor dem Signal die alten Worker-PIDs samt
   Generationstoken erfasst. Während des begrenzten Drains dürfen ausschließlich
   diese bekannten alten Worker bei unverändertem Token unvollständig sein.
   Mindestens ein vollständig gültiger neuer Worker ist Pflicht, und sämtliche
   alten Worker müssen vor einem Erfolg verschwunden sein. Unbekannte oder
   numerisch wiederverwendete PIDs werden strikt geprüft; ihre Generation muss
   lesbar und numerisch sein. Für systemd,
   supervisord und Readiness gibt es keine Worker-Ausnahme. Vor Fetch und
   Restart sowie bei der finalen Prüfung bleibt der Modus strikt: Jeder
   vorhandene Worker muss bestehen.
9. `/readiness/` einschließlich Datenbankzugriff prüfen. Vor jedem HTTP-Versuch
   und nach einem HTTP-200-Ergebnis werden Identität, Umgebung und
   Prozessgeneration erneut geprüft. Ein persistenter Umgebungswechsel oder
   Worker-Befund während des Readiness-Aufrufs bricht deshalb vor dem Abschluss
   ab. Restrisiko R-01:
   Ein Wechsel nach der letzten Prüfung ist weiterhin nicht atomar
   ausschließbar. Es gibt kein `pkill` und keinen automatischen Rollback.

Die Warteversuche überbrücken Startphasen, in denen sich die MainPID bereits
geändert hat, argv, Worker-Kindprozess oder Prozessdaten aber noch nicht
vollständig sichtbar sind. Ein Erfolg in einem späteren Versuch ersetzt keine
der Prüfungen. Ein erst nach der letzten Readiness-Prüfung auftretender Wechsel
ist weiterhin nicht atomar ausschließbar.

Ein HUP allein aktualisiert nicht die Python-Pakete eines bereits laufenden
Masters. Bei einem Abbruch der Laufzeitprüfung zuerst den tatsächlichen
Startbefehl, die Paketbasis und `VENV_DIR` angleichen. Eine abweichende
produktive Umgebung nicht während einer isolierten Abnahme verändern.

Die Identitätsprüfung wertet die Position einzelner argv-Einträge aus, nicht
einen Substring über die gesamte Commandline. argv0 muss dem Muster `python`,
`python<major>` oder `python<major>.<minor>` entsprechen und in der
Umgebungsprüfung eindeutig als `venv/bin/python` bestätigt werden. argv1 muss
`-m`, argv2 `gunicorn` und argv3 exakt `tomb.wsgi:application` sein. Erst danach
dürfen die oben aufgeführten Allowlist-Optionen folgen. Helper-Skripte,
Python-Optionen vor dem Aufruf, App-Namen als Optionswerte, direkte Starter-
Skripte als argv0, leere Zusatzargumente und jede andere Startform werden
fail-closed abgelehnt. Da Master und Worker ohne `setproctitle` dieselbe argv
haben können, muss mindestens ein Worker-Kindprozess nachweisbar sein. Jeder
vorhandene Worker durchläuft zusätzlich dieselben Interpreter- und
Umgebungsprüfungen wie der Master.

Der Prozess-CWD muss kanonisch `ACTIVE_APP_DIR` entsprechen. `gunicorn.conf.py`
sowie eine Moduldatei oder ein Paket namens `gunicorn` in diesem Verzeichnis
sind unzulässig. Dadurch werden weder die Standardkonfiguration noch die
Modulauflösung von `-m gunicorn` umgeleitet. `realpath -m` kanonisiert Pfade
vor dem Vergleich. Worker-Kindprozesse werden über `ps -eo pid=,ppid=`
ermittelt, weil `/proc/.../children` ein optionales Kernel-Interface ist.
Ein `ps`-Fehlerstatus, auch mit Teilausgabe, sowie leere oder mehrdeutige
Tabellenzeilen brechen die Prüfung ab.

Die argv-, Env- und Maps-Prüfung erkennt tatsächliche Python-user-site-Pfade
auch in Optionswerten und nach Normalisierung von `..`. Ein Access-Log oder eine
andere Nicht-Paketdatei unter `.local/share` ist dagegen kein Paketbefund;
`.localized` wird ebenfalls nicht mit `.local` verwechselt. Einträge in
`PYTHONPATH` und `--pythonpath` müssen vorhandene absolute Verzeichnisse sein.
Ihre kanonischen Pfade müssen innerhalb des aktiven App- oder venv-Baums liegen.
Relative, leere, fehlende, externe und tatsächliche user-site-Pfade werden
abgelehnt. Das echte `site-packages` der vertrauten venv ist erlaubt. Andere
App- oder venv-Suchpfade mit einer Gunicorn-Moduldatei oder einem Paket dieses
Namens werden abgelehnt. PID- und Logpfade werden kanonisiert, relative Angaben
werden gegen `ACTIVE_APP_DIR` aufgelöst; die Dateien müssen nicht bereits
existieren. Tatsächliche user-site-Paketpfade bleiben auch dort verboten.
`GUNICORN_CMD_ARGS` darf fehlen oder leer sein. Ein gesetzter Wert wird wie von
Gunicorn mit `shlex` gelesen, akzeptiert wird aber nur eine nicht quotierte,
whitespace-getrennte Teilmenge der Allowlist. Anführungszeichen, Backslashes
und Shell-Metazeichen sind unzulässig. Jede argv- und Env-Option wird
validiert, auch wenn eine spätere Option sie überschreibt. Eine leere
Prozessumgebung, fehlendes `PATH` oder `HOME`, fehlendes oder abweichendes
`PYTHONNOUSERSITE=1`, unzulässiges `GUNICORN_CMD_ARGS`, gesetztes `PYTHONHOME`,
`PYTHONSAFEPATH` oder `PYTHONPLATLIBDIR`, doppelte sicherheitsrelevante
Umgebungsvariablen sowie ein `ps`-Fehlerstatus brechen ab. Schon das
Vorhandensein von `PYTHONSAFEPATH` oder `PYTHONPLATLIBDIR`, auch mit leerem
Wert, wird abgelehnt, weil diese Variablen die Suchpfad-Rekonstruktion
verändern können. `VIRTUAL_ENV` darf bei einem absolut nachgewiesenen
Interpreter aus der aktivierten venv fehlen. Die Prozessstartzeit im Generationstoken muss aus
Ziffern bestehen; leere, negative oder nichtnumerische Werte werden abgelehnt.

`setproctitle` kann den Startbefehl durch einen Prozesstitel wie
`gunicorn: master [...]` ersetzen. Ist der Interpreter dadurch nicht mehr
eindeutig ableitbar, bricht das Skript absichtlich ab. Gunicorn für ein Update
so starten, dass Interpreter und `tomb.wsgi` in den Prozessdaten eindeutig
bleiben. Readiness allein ersetzt diesen Umgebungsnachweis nicht.

Bei einem Abbruch stoppen, Fehlermeldung, Git-Head, Datenbankstand und
Backup-Pfad notieren. Nach der Fehlerbehebung denselben Update-Befehl erneut
ausführen. Vor einem manuellen Rollback die Wiederherstellungsanleitung und die
Sidecar-Metadaten verwenden. Ein Abbruch nach dem Merge ist nicht automatisch
atomar; Git-, Python- und Datenbankstand können dann unterschiedlich sein.

Für einen Wiederanlauf legt das Skript nach der ersten Bestätigung die Datei
`.tomb-update-state` im konfigurierten `BACKUP_DIR` an, standardmäßig also
`~/backups/tomb/.tomb-update-state`. Sie enthält den ursprünglichen
`SOURCE_COMMIT`, das Update-Ziel und den Fingerprint des damaligen
Migrationsstands. Bei einem erneuten Lauf wird der Commit nur übernommen, wenn
der aktuelle Fingerprint zum gespeicherten Quellstand passt oder der aktuelle
Code nachweisbar zur bereits migrierten Datenbank passt. Andernfalls bricht das
Skript vor dem Backup ab. Die Datei nach einem Abbruch nicht löschen; nach einem
erfolgreichen Update wird sie automatisch entfernt. Die Prüfung ist bewusst
fail-closed: TOMB verwendet derzeit keine Squashes oder Replacements. Werden
solche später eingeführt oder Migrationseinträge manuell verändert, ist die
Prüfung vor der Freigabe anzupassen und gesondert zu testen; bis dahin bricht
das Skript lieber sicher ab, als ein Backup falsch zuzuordnen.

## Backup-Wiederherstellung

Das Update-Backup enthält nur das `public`-Schema einschließlich der
`django_migrations`-Tabelle. Es enthält keine `.env`, keine virtuelle Umgebung,
keine hochgeladenen Medien und keinen vollständigen Server-Backup. Die Datei
`<backup>.sql.gz.meta` nennt mit `SOURCE_COMMIT` den Code-Stand der gesicherten
Daten und mit `TARGET_COMMIT` das geplante Update-Ziel. `SOURCE_MIGRATIONS_SHA256`
dokumentiert den zugehörigen Migrationsstand und unterstützt die Prüfung nach
einem Wiederanlauf.

Auf Uberspace sind die automatisch installierten PostGIS-Objekte gemäß der
dortigen Backup-Anleitung vom Dump ausgenommen. Die Zieldatenbank muss diese
Erweiterungen daher bereits enthalten. Eine frische Uberspace-Datenbank erfüllt
diese Voraussetzung. Das Backup ist nicht als vollständiger Dump für einen
beliebigen leeren Datenbankserver geeignet.

Die SQL-Datei enthält durch `pg_dump --clean --if-exists` Löschanweisungen. Ein
Restore ist destruktiv. Zuerst immer in einer frischen, vorbereiteten
Zieldatenbank mit dem passenden Code-Stand üben, nicht in einer bereits
migrierten Datenbank. Neue Tabellen und Fremdschlüssel können einen Restore in
ein später verändertes Schema sonst abbrechen.

### Restore-Test in einer separaten Datenbank

1. Anwendung kontrolliert stoppen und Backup sowie Sidecar-Datei eindeutig prüfen.
2. Eine neue Datenbank anlegen, deren Name mit dem Uberspace-Benutzernamen beginnt.
3. Den `SOURCE_COMMIT` in einem separaten Worktree auschecken und dessen
   Requirements installieren.
4. Den Dump transaktional einspielen und danach Migrationsstand und Integrität
   mit auf die Testdatenbank gerichteter Umgebung prüfen.

```bash
source "$HOME/.tomb.conf"
export BACKUP_FILE="$HOME/backups/tomb/tomb_YYYYMMDD_HHMMSS_PID.sql.gz"
export RESTORE_DB="${USER}_tomb_restore"
cat "${BACKUP_FILE}.meta"
uberspace tool postgresql database add "$RESTORE_DB"

SOURCE_COMMIT=$(sed -n 's/^SOURCE_COMMIT=//p' "${BACKUP_FILE}.meta")
git -C "$APP_DIR" worktree add "$HOME/tomb-restore" "$SOURCE_COMMIT"
cd "$HOME/tomb-restore"
python3.14 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
python -m pip check
cp "$APP_DIR/.env" .env
chmod 600 .env

set -o pipefail
gunzip -c "$BACKUP_FILE" | psql -v ON_ERROR_STOP=1 --single-transaction \
  --dbname="$RESTORE_DB" --host="${DB_HOST:-localhost}" \
  --port="${DB_PORT:-5432}" --username="$DB_USER"

DB_NAME="$RESTORE_DB" python manage.py migrate --check
DB_NAME="$RESTORE_DB" python manage.py check_integrity
```

`ON_ERROR_STOP=1` bricht bei SQL-Fehlern ab, `--single-transaction` macht den
Restore transaktional und `pipefail` meldet auch einen Fehler von `gunzip`.
Die Umgebung mit `DB_NAME="$RESTORE_DB"` überschreibt beim Django-Start den
Wert aus der kopierten `.env`, ohne die Produktionsdatei zu verändern.

### Produktiven Restore ausführen

Erst nach erfolgreichem Test die Anwendung erneut stoppen, im produktiven
App-Verzeichnis exakt denselben `SOURCE_COMMIT` und dessen Requirements
verwenden und Backup sowie Ziel-Datenbank noch einmal ausdrücklich prüfen.
Dann denselben transaktionalen `psql`-Aufruf mit dem produktiven `DB_NAME`
ausführen. Anschließend Migrationsstand, Integrität, Anwendungsstart, Login und
Readiness prüfen. Vor dem produktiven Restore ein zusätzliches Backup des
aktuellen Stands erstellen.

Vor der ersten produktiven Verwendung von 0.1.4 müssen Update und
Wiederherstellung auf einem PostgreSQL-Testsystem mit einer Kopie der Daten
geübt werden.

## Releases

```bash
bash ~/tomb/scripts/release.sh v0.1.4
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
- Der lokale Readiness Check gegen `127.0.0.1` funktioniert auch bei einer Bindung an `0.0.0.0`.

### Update bricht vor dem Merge ab

- Die Meldung betrifft meist einen unsauberen Arbeitsbaum, ein fehlendes venv,
  eine fehlende Dienst- oder PID-Konfiguration, einen nicht laufenden Prozess,
  einen falschen Tag oder eine fehlende Fast-Forward-Ahnenschaft.
- Lokale Änderungen nicht automatisch stashen oder überschreiben.

## Quellen

- [Uberspace 8: PostgreSQL, Zugangsdaten und Dumps](https://u8manual.uberspace.de/database_postgresql/)
- [Uberspace 8: systemd-Benutzerdienste](https://u8manual.uberspace.de/services_systemd/)
- [Uberspace 8: Web-Backends](https://u8manual.uberspace.de/web_backends/)
- [Uberspace 8: Python und virtuelle Umgebungen](https://u8manual.uberspace.de/lang_python/)

## Genre-Grundliste

Siehe [genres.de.md](genres.de.md). Import mit `python manage.py seed_genres`.
