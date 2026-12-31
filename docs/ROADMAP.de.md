# TOMB-Roadmap bis 1.0.0

Technische Grundlage ist der [Code-Stand 49d45d1](https://github.com/achlys75/tomb/commit/49d45d17ac0773edc069cb52ae3eed22a9369a29). Zielversion ist 1.0.0. Die Versionsnummern sind Planungswerte, keine bereits erstellten Tags oder Releases.

## Versionslogik

- Hauptversion `X.0.0`: ein abgeschlossener Produktmeilenstein oder inkompatible Änderungen. 1.0.0 bündelt den geplanten Funktionsumfang und die produktive Abnahme.
- Unterversion `X.Y.0`: ein neues Funktionspaket.
- Patchversion `X.Y.Z`: Fehler-, Sicherheits- und Datenintegritätskorrekturen ohne neues Funktionspaket.
- Testversionen folgen weiterhin der Projektregel mit ungerader Patchnummer und Beta-Suffix. Git-Tags und Releases werden nur nach ausdrücklicher Freigabe erstellt.

## Django-Strategie

Aktuell ist Django 6.1.4 die stabile Version. Django 6.2 LTS befindet sich noch in Entwicklung; die finale Veröffentlichung ist laut offizieller Roadmap für April 2027 geplant ([Django Download](https://www.djangoproject.com/download/), [Django 6.2 Roadmap](https://www.djangoproject.com/download/6.2/roadmap/)).

- Ab 0.2.0 wird die jeweils aktuelle stabile Django-6.1.x-Version verwendet und durch eine Lockdatei reproduzierbar festgelegt. Die Anforderungsgrenze lautet dann `Django>=6.1,<6.2`.
- Django 5.2 LTS ist nicht mehr das Ziel.
- Die spätere Migration auf Django 6.2 LTS ist ein eigenes Arbeitspaket und unabhängig von TOMB 1.0.0. Sie ist weder Voraussetzung noch Bestandteil dieses Releases.

## DEBUG und Testversionen

- Offizielle Versionen verwenden immer `DEBUG=False`, unabhängig von einer geraden oder ungeraden Patchnummer.
- Prereleases benötigen `DEBUG=True` nicht. Automatisierte Tests und Staging-Systeme sollen ebenfalls mit `DEBUG=False` sowie Logging und Fehlerberichten laufen.
- `DEBUG=True` ist nur vorübergehend für Diagnosen auf einer lokalen oder isolierten, nicht öffentlich erreichbaren Testinstallation zulässig.
- Die Einstellung wird nicht automatisch aus der Versionsnummer abgeleitet. Eine Testversion wie `0.1.1-beta.1` darf auf der isolierten Testinstanz `DEBUG=True` verwenden. Offizielle Versionen wie `0.1.1` und `0.1.2` verwenden immer `DEBUG=False`.
- Django warnt vor detaillierten Fehlerseiten mit Umgebungsinformationen im Debug-Modus ([Django Settings](https://docs.djangoproject.com/en/6.1/ref/settings/)).

## 0.1.x: Patchversionen für Stabilisierung

Die Stabilisierung wird als 0.1.1, 0.1.2 und weitere Patchversionen ausgeliefert. Die Reihenfolge innerhalb dieser Patchreihe folgt Risiko und Datenverlustgefahr.

- Genre-Filter mit leerer Option für „Alle Genres“, sichtbare Login-Fehler und korrekter Template-Name für die Passwort-Zurücksetzung ([media_list.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/catalog/media_list.html), [login.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/registration/login.html)).
- Datumsfelder mit `%Y-%m-%d` und `type="date"`, Validierung negativer Zahlen und Prüfung `due_date >= loan_date` ([forms.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/forms.py)).
- Kaufpreis `0,00` anzeigen und überfällige Ausleihen zurückbuchen ([media_detail.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/catalog/media_detail.html)).
- Ungültige Media-IDs bei externen Verknüpfungen abfangen. Die vollständige Validierung externer Quellen, IDs und URLs bleibt ein separates Arbeitspaket ([views.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/views.py)).
- Genre-Löschung an die vorhandene Bestätigungsseite anbinden. Der Genrebaum sendet derzeit direkt ein POST ([_genre_tree.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/catalog/_genre_tree.html)).
- `DEBUG` standardmäßig deaktivieren, Secret-Key-Fallback entfernen, sichere Cookies und HTTPS-Einstellungen ergänzen sowie `.env`-Rechte restriktiv setzen ([settings.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/tomb/settings.py)).
- Medium und Detaildaten transaktional speichern. Constraints für Hauptgenres, Item-Zyklen und Verleihzeiträume ergänzen. Den Dubletten-Merge in Migration `0006` für Neuinstallationen absichern ([models.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/models.py)).
- `venv`-Pfade, Stash-Verhalten, `pg_dump`, Gunicorn-Stopp und kontrollierte Dependency-Updates in Installation und Update reparieren ([update.sh](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/scripts/update.sh)).

Für 0.1.3 sind die kritischen Hotfixes gebündelt: Genre-Auswahl beim Bearbeiten und Typwechsel erhalten, Genre-Löschung mit `PROTECT` kontrollieren, Genre-Zyklen in Formularen, ORM und PostgreSQL verhindern, Genre-Verwaltung auf Staff beschränken, `reset_genres` atomar ausführen, doppelte Rückgaben unverändert lassen, lokale Rückgabedaten verwenden und ungültige Filter abfangen. Installation, Update und Wiederherstellungsdokumentation werden gleichzeitig gehärtet.

Nicht Bestandteil dieses Hotfix-Releases sind benutzerdefinierte Hauptgenre-Zuordnungen, vollständige Rechte für globale Genres, externe Referenzvalidierung, `seed_genres`-Übersetzungsschutz, Login-Rate-Limiting, rekursive Item-Bearbeitung und der Wechsel zu Django 6.1.

Abnahme: Update und Backup-Wiederherstellung laufen auf einem PostgreSQL-Testsystem erfolgreich. Die automatisierten Tests sowie Browser-Rundläufe für Medien und Genres bestehen in Deutsch und Englisch. Ungültige Eingaben verursachen keinen Datenverlust und keinen Serverfehler.

## 0.1.4: Betriebs- und Integritätshärtung, in Vorbereitung

Version 0.1.4 bleibt wie die übrigen 0.1.x-Releases auf Django 5.2. Der Wechsel
zu Django 6.1 ist weiterhin für 0.2.0 geplant. Für 0.1.4 sind folgende
Korrekturen vorgesehen:

- Den annotierten Ziel-Tag nach `git fetch`, aber vor Backup und Working-Tree-
  Änderungen auflösen und anschließend exakt den geprüften Commit per
  Fast-Forward übernehmen. `flock`, zwei Bestätigungen, konsistente
  `pg_dump`-Snapshots mit Commit-Metadaten sowie Requirements-Installation
  und `pip check` bei
  jedem Wiederanlauf härten den Update-Prozess.
- Restore-Anleitungen auf eine frische Zieldatenbank, passenden `SOURCE_COMMIT`,
  `ON_ERROR_STOP=1`, `psql --single-transaction` und `pipefail` umstellen.
- Für Uberspace 8 systemd-Benutzerdienste in Installation und Update
  unterstützen. Supervisord und PID bleiben nur explizite Altfälle.
- Einen Readiness-Endpunkt mit Datenbankprüfung, HTTPS-Ausnahme und
  `Cache-Control: no-store` für alle Antworten einschließlich HTTP 405
  bereitstellen.
- Genre- und Item-Hierarchieänderungen mit transaktionsbezogenen PostgreSQL-
  Advisory-Locks in Statement-Triggern serialisieren. Die Sperren werden vor
  Zeilen- und Fremdschlüsselsperren erworben, damit parallele Transaktionen
  weder Deadlocks noch Zyklen erzeugen.
- Widersprüchliche Ausleihzustände durch Modellvalidierung, einen
  Datenbank-Constraint und `check_integrity` verhindern.

Abnahme: Die vollständige Suite sowie Neuinstallation und Upgrades direkt von
0.1.2 und 0.1.3 bestehen unter Django 5.2 und PostgreSQL 18. Die
Parallelitätstests enden ohne Deadlocks und Zyklen. Bei zwischenzeitlich
weiter fortgeschriebenem `main` wird mit
`TARGET_TAG` exakt der Tag-Commit installiert. Falsche oder nicht annotierte
Tags und fehlende Fast-Forward-Ahnenschaft verändern die Installation nicht.
Ein abgebrochener Requirements-Lauf ist durch Wiederanlauf reparierbar. systemd,
HTTPS-Redirect, Datenbankausfall und Readiness werden real geprüft, einschließlich
`Cache-Control: no-store` bei HTTP 405. Backup und Restore gelingen in einer
frischen Datenbank mit identischen Daten. Deutscher
und englischer Browser-Rundlauf bestehen. Tag und stabiles Release werden erst
nach erfolgreicher Abnahme und ausdrücklicher Freigabe erstellt.

Weiterhin nicht Bestandteil von 0.1.4 sind die unter 0.2.0 geplanten Rechte-,
Referenzvalidierungs-, Login-Schutz-, Item-Bearbeitungs- und Django-Themen.

## 0.2.0: Rechte, aktuelle Django-Version und Qualitätssicherung

- Rechte für globale Genres einführen: ansehen, anlegen, ändern und löschen. Das Löschen zeigt vorher die Auswirkungen auf Untergenres und Medienzuordnungen.
- Benutzerdefinierte Hauptgenres den Medientypen zuordenbar machen und zulässige Genre-Zuordnungen serverseitig validieren.
- Externe Quellen, IDs und URL-Schemata validieren, individuelle Genre-Übersetzungen beim Seed schützen und fehlgeschlagene Login-Versuche begrenzen.
- Items rekursiv einschließlich direkter Bearbeitung und Löschung darstellen.
- Auf die aktuelle stabile Django-6.1.x-Version umstellen und eine Lockdatei einführen. Dabei die veralteten `CheckConstraint`-Parameter von `check` auf `condition` umstellen.
- Automatisierte PostgreSQL-Tests für Migrationen, Neuinstallation, Upgrade, Formulare, Verleih, Rechte, Besitzertrennung und Transaktionen aufbauen.
- Browser-Tests für Genre-Filter, Login, Medienformulare und rekursive Items ergänzen.
- CI für jeden Pull Request und versionierte, möglichst lokal ausgelieferte JavaScript-Abhängigkeiten einrichten ([base.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/base.html)).
- Lizenz und Rechteinhaber klären, bevor eine `LICENSE`-Datei mit dem vollständigen Lizenztext angelegt wird.

Abnahme: CI ist grün. Nutzer ohne Genre-Recht können keine globalen Genres verändern. Neuinstallation und Upgrade bestehen dieselben Tests.

## 0.3.0: Benutzerverwaltung sowie Medien- und Genre-Import/Export

- Mehrere Nutzerkonten mit einer eigenen Verwaltungsansicht anlegen, deaktivieren und Rollen zuweisen. Django Auth und Admin bleiben die technische Grundlage, die Bedienung soll aber nicht nur über den Django-Admin erfolgen.
- Passwort- und E-Mail-Verwaltung mit aktueller Passwortabfrage beziehungsweise E-Mail-Bestätigung.
- Besitzertrennung und Rechte mit mindestens zwei Nutzerkonten testen.
- Medienexport und -import als CSV und JSON mit Feldzuordnung, Vorschau, Duplikaterkennung und Fehlerbericht.
- Die vollständige Genreliste wird ebenfalls als CSV und JSON importiert und exportiert. Erfasst werden englischer kanonischer Name, Parent-Beziehung und sämtliche `GenreTranslation`-Einträge.
- Der Genre-Export enthält die globale Liste ohne personenbezogene Mediendaten. Der Genre-Import verändert globale Daten und erfordert deshalb ein eigenes Import-Recht.
- Beim Genre-Import werden Baumstruktur und Übersetzungen in einer Vorschau gezeigt. Duplikate und Konflikte werden explizit aufgelöst. Neue Genres benötigen weiterhin englische und deutsche Namen.

Abnahme: Ein Administrator kann ein zweites Konto anlegen und deaktivieren, ohne den Django-Admin zu verwenden. Nutzer sehen nur ihre eigenen Medien. Medien und Genreliste durchlaufen Export und Reimport ohne ungewollte Duplikate. Genrebaum, Parent-Beziehungen und Übersetzungen bleiben erhalten. Unberechtigte Nutzer können die globale Genreliste nicht verändern.

## 0.4.0: Kontrollierte Importe aus externen Datenbanken

- Die vorhandene externe Suche von der Referenzverknüpfung und Synchronisation zu einem vollständigen Medienimport ausbauen ([urls.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/urls.py)).
- RPGGeek, BGG, Discogs und weitere Quellen verwenden denselben Importprozess mit Vorschau, Feldzuordnung, Duplikatprüfung und Fehlerbericht.
- API-Zugänge und Nutzungsbedingungen werden je Quelle gesondert geprüft.

Abnahme: Ein externer Treffer wird erst nach sichtbarer Bestätigung als Medium angelegt. Vorhandene Medien werden nicht unkontrolliert überschrieben oder dupliziert.

## 0.5.0: PDF-Import und weitere Dateiimporte

- PDF-Import erst nach dem CSV-Import bauen.
- OCR, Seitenvorschau und manuelle Bestätigung vor dem Speichern vorsehen.
- Weitere Datei- und Datenbankimporter an denselben kontrollierten Importprozess anbinden.

Abnahme: Fehlerhafte oder mehrdeutige PDF-Inhalte werden zur Prüfung angezeigt und nicht stillschweigend übernommen.

## 0.6.0: Große UI-Überarbeitung

- Konsistentes Designsystem mit wiederverwendbaren Formularen, Tabellen, Dialogen und Fehlermeldungen.
- Zuerst Medienliste und Formulare, danach Detailansicht und Administration überarbeiten.
- Responsive Darstellung, Tastaturbedienung und barrierearme Interaktionen durchgehend prüfen.

Abnahme: Die Oberfläche verwendet einheitliche Interaktionen und bleibt auf kleinen Displays vollständig bedienbar.

## 0.7.0: API und PWA

- Versionierte API mit denselben Besitzer- und Rechteprüfungen wie die Webanwendung.
- Authentifizierung für mobile Clients sowie Sync- und Konfliktkonzept für Offline-Änderungen.
- Progressive Web App als ersten mobilen Client auf dieser API aufbauen.

Abnahme: API-Tests mit mindestens zwei Nutzern bestätigen die Datentrennung. Die PWA greift nicht direkt auf die Datenbank zu. Offline-Konflikte werden sichtbar aufgelöst.

## 0.8.0: KI-Anbindung

- KI erst nach API und PWA einführen.
- Datenschutzkonzept und ausdrückliche Datenfreigabe vor jeder externen Übertragung.
- Erste Anwendungsfälle: Metadatenvorschläge, Duplikatprüfung und Importzuordnung.
- Kein automatisches Überschreiben vorhandener Werte durch KI.

Abnahme: Kein Medium wird ohne Nutzerbestätigung durch KI verändert. Die übertragenen Daten sind vor der Übertragung sichtbar.

## 0.9.0: Android-Beta

- Native Android-App auf Grundlage der stabilen API und der PWA-Erfahrungen als Beta entwickeln.
- Mobile Authentifizierung, Sync und Offline-Konflikte vollständig testen.

Abnahme: Die Android-App greift nicht direkt auf die Datenbank zu. Rechte und Datentrennung entsprechen der Webanwendung. Offline-Konflikte werden nicht stillschweigend überschrieben.

## 0.10.0: Kontosicherheit und tipareth.net

- 2FA und Passkeys erst nach den vorgenannten Funktionspaketen einführen.
- Erst danach die tipareth.net-Anbindung mit klaren Rollen und Datenfreigaben umsetzen.

Abnahme: Ein allein bekannt gewordenes Passwort reicht nicht für eine Kontoübernahme. Die Netzwerk-Anbindung überträgt nur ausdrücklich freigegebene Daten.

## 1.0.0: Produktivreife

- Android-App aus der Beta überführen und die vollständige Dokumentation aktualisieren.
- Abschlussprüfung für Sicherheit, Datenschutz, Rechte, Importe und Exporte, Barrierefreiheit, Backup und Wiederherstellung.
- Upgrade-Test von 0.10.x auf 1.0.0 mit PostgreSQL und anschließendem Restore-Test.
- Die zum Release-Zeitpunkt verwendete Django-Version gesondert dokumentieren. TOMB 1.0.0 ist nicht an Django 6.2 gekoppelt.

Release-Blocker sind kritische Sicherheitslücken, Datenverlust, fehlgeschlagene Wiederherstellung, ungelöste Rechteprobleme und fehlerhafte Import-/Export-Rundläufe für Genres. Der Tag `v1.0.0` wird erst nach ausdrücklicher Freigabe erstellt.

## Versionsunabhängige Django-6.2-Migration

- Nach der finalen Veröffentlichung von Django 6.2 LTS ein separates Update mit `Django>=6.2,<6.3` vorbereiten.
- Abhängigkeiten, Deprecations, Migrationen und das gesamte Testpaket prüfen. Backup und Wiederherstellung vor dem produktiven Umstieg testen.
- Die passende TOMB-Version erst anhand der tatsächlichen Änderungen festlegen. Die Migration kann vor oder nach TOMB 1.0.0 erfolgen.

## Versionierung nach 1.0.0

- 1.0.x enthält nur Fehler- und Sicherheitskorrekturen.
- 1.1.0 und weitere Unterversionen enthalten neue Funktionen.
- 2.0.0 ist für inkompatible Änderungen oder einen neuen grundlegenden Produktmeilenstein vorgesehen.
