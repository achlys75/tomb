# Installation auf Uberspace

## Voraussetzungen

- Uberspace Account (v8)
- SSH-Zugang

## Schritt-für-Schritt

### 1. Repository klonen

```bash
git clone https://github.com/achlys75/tomb.git ~/tomb
cd ~/tomb
```

### 2. Virtuelle Umgebung

```bash
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 3. PostgreSQL Datenbank

```bash
# Zusätzliche Datenbank für Tomb erstellen
uberspace tool postgresql database add tomb

# Kredit geben
uberspace tool postgresql user grant tomb --database tomb
```

### 4. Konfiguration

```bash
cp .env.example .env
nano .env
```

Setze:

```
DJANGO_SECRET_KEY=<generiere-mit-python>
DEBUG=False
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,deinedomain.uberspace.de
CSRF_TRUSTED_ORIGINS=https://deinedomain.uberspace.de

DB_NAME=<deinuser>_tomb
DB_USER=<deinuser>
DB_PASSWORD=<dein-db-passwort>
DB_HOST=localhost
DB_PORT=5432
```

### 5. Migrationen

```bash
python manage.py migrate
python manage.py createsuperuser
python manage.py collectstatic
```

### 6. Gunicorn starten

Wichtig: Binde auf `0.0.0.0`, nicht `127.0.0.1`!

```bash
gunicorn tomb.wsgi:application --bind 0.0.0.0:8001 --daemon
```

### 7. Web-Backend konfigurieren

```bash
uberspace web backend add deinedomain.uberspace.de/ port 8001
```

Prüfe:

```bash
uberspace web backend list
```

### 8. Test

Öffne https://deinedomain.uberspace.de im Browser.

## Troubleshooting

### 400 Bad Request
- Prüfe `DJANGO_ALLOWED_HOSTS` in `.env`
- Host muss in der Liste stehen

### 403 CSRF Failed
- Prüfe `CSRF_TRUSTED_ORIGINS` in `.env`
- Muss `https://deinedomain.uberspace.de` enthalten

### Port bereits belegt
- Prüfe mit `lsof -i :8001`
- Verwende anderen Port (z.B. 8002)

### Gunicorn lauscht nicht auf 0.0.0.0
- Uberspace Web-Backends erfordern `0.0.0.0` oder `::`
- `127.0.0.1` funktioniert nicht!