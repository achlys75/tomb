# TOMB-Roadmap bis 1.0.0

Grundlage ist der geprüfte [Code-Stand 49d45d1](https://github.com/achlys75/tomb/commit/49d45d17ac0773edc069cb52ae3eed22a9369a29). Zielversion ist 1.0.0. Die Versionsnummern sind Planungswerte, keine bereits erstellten Tags oder Releases.

## Versionslogik

- Hauptversion `X.0.0`: ein abgeschlossener Produktmeilenstein oder inkompatible Änderungen. 1.0.0 bündelt den geplanten Funktionsumfang und die produktive Abnahme.
- Unterversion `X.Y.0`: ein neues Funktionspaket.
- Patchversion `X.Y.Z`: Fehler-, Sicherheits- und Datenintegritätskorrekturen ohne neues Funktionspaket.
- Testversionen folgen weiterhin der Projektregel mit ungerader Patchnummer und Beta-Suffix. Git-Tags und Releases werden nur nach ausdrücklicher Freigabe erstellt.

## Django-Strategie

Aktuell ist Django 6.1.4 die stabile Version. Django 6.2 LTS befindet sich noch in Entwicklung; die finale Veröffentlichung ist laut offizieller Roadmap für April 2027 geplant ([Django Download](https://www.djangoproject.com/download/), [Django 6.2 Roadmap](https://www.djangoproject.com/download/6.2/roadmap/)).

- Ab 0.2.0 wird die jeweils aktuelle stabile Django-6.1.x-Version verwendet und durch eine Lockdatei reproduzierbar festgelegt. Die Anforderungsgrenze lautet dann `Django>=6.1,<6.2`.
- Vor 1.0.0 erfolgt der Wechsel auf Django 6.2 LTS mit `Django>=6.2,<6.3`.
- Django 5.2 LTS ist nicht mehr das Ziel. Ein Upgrade auf 6.2 wird erst nach dessen finaler Veröffentlichung eingeplant.

## 0.1.x: Patchversionen für Stabilisierung

Die bestätigten Fehler werden als 0.1.1, 0.1.2 und weitere Patchversionen ausgeliefert. Die Reihenfolge innerhalb dieser Patchreihe folgt Risiko und Datenverlustgefahr.

- Genre-Filter mit leerer Option für „Alle Genres“, sichtbare Login-Fehler und korrekter Template-Name für die Passwort-Zurücksetzung ([media_list.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/catalog/media_list.html), [login.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/registration/login.html)).
- Datumsfelder mit `%Y-%m-%d` und `type="date"`, Validierung negativer Zahlen und Prüfung `due_date >= loan_date` ([forms.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/forms.py)).
- Kaufpreis `0,00` anzeigen, überfällige Ausleihen zurückbuchen und Items rekursiv einschließlich Bearbeiten und Löschen darstellen ([media_detail.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/catalog/media_detail.html)).
- Ungültige POST-IDs bei externen Verknüpfungen abfangen ([views.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/views.py)).
- Genre-Löschung an die vorhandene Bestätigungsseite anbinden. Der Genrebaum sendet derzeit direkt ein POST ([_genre_tree.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/catalog/_genre_tree.html)).
- `DEBUG` standardmäßig deaktivieren, Secret-Key-Fallback entfernen, sichere Cookies und HTTPS-Einstellungen ergänzen, Login-Versuche begrenzen und `.env`-Rechte restriktiv setzen ([settings.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/tomb/settings.py)).
- Medium und Detaildaten transaktional speichern. Constraints für Hauptgenres, Item-Zyklen und Verleihzeiträume ergänzen. Den Dubletten-Merge in Migration `0006` für Neuinstallationen absichern ([models.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/models.py)).
- `venv`-Pfade, Stash-Verhalten, `pg_dump`, Gunicorn-Stopp und kontrollierte Dependency-Updates in Installation und Update reparieren ([update.sh](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/scripts/update.sh)).

Abnahme: Update und Backup-Wiederherstellung laufen auf einem PostgreSQL-Testsystem erfolgreich. Ungültige Eingaben verursachen keinen Datenverlust und keinen 500er.

## 0.2.0: Rechte, aktuelle Django-Version und Qualitätssicherung

- Rechte für globale Genres einführen: ansehen, anlegen, ändern und löschen. Das Löschen zeigt vorher die Auswirkungen auf Untergenres und Medienzuordnungen.
- Auf die aktuelle stabile Django-6.1.x-Version umstellen und eine Lockdatei einführen.
- Automatisierte PostgreSQL-Tests für Migrationen, Neuinstallation, Upgrade, Formulare, Verleih, Rechte, Besitzertrennung und Transaktionen aufbauen.
- Browser-Tests für Genre-Filter, Login, Medienformulare und rekursive Items ergänzen.
- CI für jeden Pull Request, GPL-Lizenzdatei und versionierte, möglichst lokal ausgelieferte JavaScript-Abhängigkeiten einrichten ([base.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/base.html)).

Abnahme: CI ist grün. Nutzer ohne Genre-Recht können keine globalen Genres verändern. Neuinstallation und Upgrade bestehen dieselben Tests.

## 0.3.0: Nutzerkonto sowie Medien- und Genre-Import/Export

- Passwort- und E-Mail-Verwaltung mit aktueller Passwortabfrage beziehungsweise E-Mail-Bestätigung.
- Medienexport und -import als CSV und JSON mit Feldzuordnung, Vorschau, Duplikaterkennung und Fehlerbericht.
- Die vollständige Genreliste wird ebenfalls als CSV und JSON importiert und exportiert. Erfasst werden englischer kanonischer Name, Parent-Beziehung und sämtliche `GenreTranslation`-Einträge.
- Der Genre-Export enthält die globale Liste ohne personenbezogene Mediendaten. Der Genre-Import verändert globale Daten und erfordert deshalb ein eigenes Import-Recht.
- Beim Genre-Import werden Baumstruktur und Übersetzungen in einer Vorschau gezeigt. Duplikate und Konflikte werden explizit aufgelöst. Neue Genres benötigen weiterhin englische und deutsche Namen.

Abnahme: Medien und Genreliste durchlaufen Export und Reimport ohne ungewollte Duplikate. Genrebaum, Parent-Beziehungen und Übersetzungen bleiben erhalten. Unberechtigte Nutzer können die globale Genreliste nicht verändern.

## 0.4.0: Kontrollierte Importe aus externen Datenbanken

- Die vorhandene externe Suche von der Referenzverknüpfung und Synchronisation zu einem vollständigen Medienimport ausbauen ([urls.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/urls.py)).
- RPGGeek, BGG, Discogs und weitere Quellen verwenden denselben Importprozess mit Vorschau, Feldzuordnung, Duplikatprüfung und Fehlerbericht.
- API-Zugänge und Nutzungsbedingungen werden je Quelle gesondert geprüft.

Abnahme: Ein externer Treffer wird erst nach sichtbarer Bestätigung als Medium angelegt. Vorhandene Medien werden nicht unkontrolliert überschrieben oder dupliziert.

## 0.5.0: Kontosicherheit und tipareth.net

- 2FA und Passkeys einführen.
- Erst danach die tipareth.net-Anbindung mit klaren Rollen und Datenfreigaben umsetzen.

Abnahme: Ein allein bekannt gewordenes Passwort reicht nicht für eine Kontoübernahme. Die Netzwerk-Anbindung überträgt nur ausdrücklich freigegebene Daten.

## 0.6.0: PDF-Import und weitere Dateiimporte

- PDF-Import erst nach dem CSV-Import bauen.
- OCR, Seitenvorschau und manuelle Bestätigung vor dem Speichern vorsehen.
- Weitere Datei- und Datenbankimporter an denselben kontrollierten Importprozess anbinden.

Abnahme: Fehlerhafte oder mehrdeutige PDF-Inhalte werden zur Prüfung angezeigt und nicht stillschweigend übernommen.

## 0.7.0: Große UI-Überarbeitung

- Konsistentes Designsystem mit wiederverwendbaren Formularen, Tabellen, Dialogen und Fehlermeldungen.
- Zuerst Medienliste und Formulare, danach Detailansicht und Administration überarbeiten.
- Responsive Darstellung, Tastaturbedienung und barrierearme Interaktionen durchgehend prüfen.

Abnahme: Die Oberfläche verwendet einheitliche Interaktionen und bleibt auf kleinen Displays vollständig bedienbar.

## 0.8.0: KI-Anbindung

- Datenschutzkonzept und ausdrückliche Datenfreigabe vor jeder externen Übertragung.
- Erste Anwendungsfälle: Metadatenvorschläge, Duplikatprüfung und Importzuordnung.
- Kein automatisches Überschreiben vorhandener Werte durch KI.

Abnahme: Kein Medium wird ohne Nutzerbestätigung durch KI verändert. Die übertragenen Daten sind vor der Übertragung sichtbar.

## 0.9.0: API, PWA und Android-Beta

- Versionierte API mit denselben Besitzer- und Rechteprüfungen wie die Webanwendung.
- Authentifizierung für mobile Clients sowie Sync- und Konfliktkonzept für Offline-Änderungen.
- Progressive Web App als optionaler Zwischenschritt und native Android-App als Beta.

Abnahme: Die Android-App greift nicht direkt auf die Datenbank zu. Offline-Konflikte werden sichtbar aufgelöst statt stillschweigend überschrieben.

## 1.0.0: Produktivreife und Django 6.2 LTS

- Wechsel auf die dann aktuelle Django-6.2-LTS-Patchversion nach deren finaler Veröffentlichung.
- Android-App aus der Beta überführen und die vollständige Dokumentation aktualisieren.
- Abschlussprüfung für Sicherheit, Datenschutz, Rechte, Importe und Exporte, Barrierefreiheit, Backup und Wiederherstellung.
- Upgrade-Test von 0.9.x auf 1.0.0 mit PostgreSQL und anschließendem Restore-Test.

Release-Blocker sind kritische Sicherheitslücken, Datenverlust, fehlgeschlagene Wiederherstellung, ungelöste Rechteprobleme und fehlerhafte Import-/Export-Rundläufe für Genres. Der Tag `v1.0.0` wird erst nach ausdrücklicher Freigabe erstellt.

## Versionierung nach 1.0.0

- 1.0.x enthält nur Fehler- und Sicherheitskorrekturen.
- 1.1.0 und weitere Unterversionen enthalten neue Funktionen.
- 2.0.0 ist für inkompatible Änderungen oder einen neuen grundlegenden Produktmeilenstein vorgesehen.

## Einordnung der Review-Berichte

- Die übernommenen Befunde wurden am aktuellen Code geprüft.
- Die RPGGeek-Token-Behauptung ist nicht live verifiziert und wird nicht als Tatsache geführt.
- Aus der bisherigen Anforderungsdatei folgt nicht, welche Django-Version auf dem Server installiert ist.
- Ein pauschaler 500er bei jeder ungültigen Medien-ID ist nicht belegt. Bestätigt ist der konkrete Risikopunkt bei der ungeprüften POST-ID der externen Verknüpfung.
- Bereits in neueren Commits behobene Punkte werden nicht erneut als offen geführt.
