# TOMB Roadmap to 1.0.0

This roadmap is based on the reviewed [code at 49d45d1](https://github.com/achlys75/tomb/commit/49d45d17ac0773edc069cb52ae3eed22a9369a29). The target version is 1.0.0. Version numbers are planning targets, not existing tags or releases.

## Versioning scheme

- Major version `X.0.0`: a completed product milestone or breaking changes. 1.0.0 combines the planned feature set and production acceptance.
- Minor version `X.Y.0`: a new feature package.
- Patch version `X.Y.Z`: bug, security, and data integrity fixes without a new feature package.
- Test versions continue to follow the project rule with an odd patch number and a beta suffix. Git tags and releases are created only after explicit approval.

## Django strategy

Django 6.1.4 is the current stable release. Django 6.2 LTS is still in development, with the final release planned for April 2027 according to the official roadmap ([Django download](https://www.djangoproject.com/download/), [Django 6.2 roadmap](https://www.djangoproject.com/download/6.2/roadmap/)).

- From 0.2.0 onward, use the current stable Django 6.1.x release and pin it with a lock file. The requirement range will be `Django>=6.1,<6.2`.
- Upgrade to Django 6.2 LTS with `Django>=6.2,<6.3` before 1.0.0.
- Django 5.2 LTS is no longer the target. The 6.2 upgrade will be scheduled only after its final release.

## 0.1.x: Stabilization patch releases

Confirmed bugs will be delivered as 0.1.1, 0.1.2, and further patch releases. Their order within this patch series follows risk and potential data loss.

- Add an empty option for “All genres” to the genre filter, visible login errors, and the correct template name for password reset ([media_list.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/catalog/media_list.html), [login.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/registration/login.html)).
- Use `%Y-%m-%d` and `type="date"` for date fields, reject negative numbers, and enforce `due_date >= loan_date` ([forms.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/forms.py)).
- Display a purchase price of `0.00`, allow overdue loans to be returned, and render items recursively including edit and delete controls ([media_detail.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/catalog/media_detail.html)).
- Reject invalid POST IDs when linking external matches ([views.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/views.py)).
- Connect genre deletion to the existing confirmation page. The genre tree currently sends a direct POST ([_genre_tree.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/catalog/_genre_tree.html)).
- Disable `DEBUG` by default, remove the secret key fallback, add secure cookie and HTTPS settings, rate-limit login attempts, and restrict `.env` permissions ([settings.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/tomb/settings.py)).
- Save media and detail data transactionally. Add constraints for root genres, item cycles, and loan periods. Secure the duplicate merge in migration `0006` for new installations ([models.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/models.py)).
- Repair `venv` paths, stash behavior, `pg_dump`, the Gunicorn stop, and controlled dependency updates in installation and update scripts ([update.sh](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/scripts/update.sh)).

Acceptance: Update and backup restore succeed on a PostgreSQL test system. Invalid input causes neither data loss nor a 500 error.

## 0.2.0: Permissions, current Django, and quality assurance

- Introduce permissions for global genres: view, create, change, and delete. Deletion shows the impact on child genres and media assignments beforehand.
- Upgrade to the current stable Django 6.1.x release and introduce a lock file.
- Build automated PostgreSQL tests for migrations, fresh installation, upgrades, forms, loans, permissions, ownership separation, and transactions.
- Add browser tests for the genre filter, login, media forms, and recursive items.
- Set up CI for every pull request, add the GPL license file, and version JavaScript dependencies while serving them locally where possible ([base.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/base.html)).

Acceptance: CI passes. Users without genre permission cannot change global genres. Fresh installations and upgrades pass the same tests.

## 0.3.0: User accounts and media/genre import/export

- Add password and email management with current-password verification or email confirmation.
- Add media export and import as CSV and JSON with field mapping, preview, duplicate detection, and error reports.
- Import and export the complete genre list as CSV and JSON as well. Include the English canonical name, parent relationship, and all `GenreTranslation` entries.
- Genre export contains the global list without personal media data. Genre import changes global data and therefore requires a separate import permission.
- Genre import shows the tree structure and translations in a preview. Duplicates and conflicts require explicit resolution. New genres continue to require English and German names.

Acceptance: Media and the genre list complete export and reimport without unintended duplicates. Genre trees, parent relationships, and translations are preserved. Unauthorized users cannot change the global genre list.

## 0.4.0: Controlled imports from external databases

- Expand the existing external search from reference linking and synchronization to a complete media import ([urls.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/urls.py)).
- Use the same import process with preview, field mapping, duplicate detection, and error reports for RPGGeek, BGG, Discogs, and additional sources.
- Review API access and terms of use separately for each source.

Acceptance: An external match becomes a medium only after visible confirmation. Existing media are not overwritten or duplicated without control.

## 0.5.0: Account security and tipareth.net

- Introduce 2FA and passkeys.
- Implement the tipareth.net integration afterward with clear roles and data approvals.

Acceptance: A compromised password alone is insufficient to take over an account. The network integration transmits only explicitly approved data.

## 0.6.0: PDF import and additional file imports

- Build PDF import after CSV import.
- Provide OCR, page preview, and manual confirmation before saving.
- Connect additional file and database importers to the same controlled import process.

Acceptance: Faulty or ambiguous PDF content is presented for review and never imported silently.

## 0.7.0: Major UI overhaul

- Create a consistent design system with reusable forms, tables, dialogs, and error messages.
- Rework the media list and forms first, followed by the detail view and administration.
- Continuously verify responsive layout, keyboard operation, and accessible interactions.

Acceptance: The UI uses consistent interactions and remains fully usable on small displays.

## 0.8.0: AI integration

- Require a privacy concept and explicit data approval before every external transfer.
- Initial use cases: metadata suggestions, duplicate detection, and import mapping.
- Never allow AI to overwrite existing values automatically.

Acceptance: No medium is changed by AI without user confirmation. Transferred data is visible before transmission.

## 0.9.0: API, PWA, and Android beta

- Build a versioned API with the same ownership and permission checks as the web application.
- Add authentication for mobile clients and a sync and conflict strategy for offline changes.
- Provide a progressive web app as an optional intermediate step and a native Android app as a beta.

Acceptance: The Android app does not access the database directly. Offline conflicts are resolved visibly rather than silently overwritten.

## 1.0.0: Production readiness and Django 6.2 LTS

- Upgrade to the then-current Django 6.2 LTS patch release after its final release.
- Move the Android app out of beta and update the complete documentation.
- Complete final reviews for security, privacy, permissions, imports and exports, accessibility, backup, and restore.
- Test the upgrade from 0.9.x to 1.0.0 with PostgreSQL, followed by a restore test.

Release blockers are critical security vulnerabilities, data loss, failed restores, unresolved permission problems, and faulty genre import/export round trips. The `v1.0.0` tag will be created only after explicit approval.

## Versioning after 1.0.0

- 1.0.x contains bug and security fixes only.
- 1.1.0 and later minor versions contain new features.
- 2.0.0 is intended for breaking changes or a new fundamental product milestone.

## Review assessment

- All adopted findings were checked against the current code.
- The RPGGeek token claim has not been verified live and is not treated as fact.
- The previous requirements file does not establish which Django version is installed on the server.
- A universal 500 error for every invalid media ID is not proven. The confirmed risk is the unchecked POST ID in the external linking workflow.
- Findings already fixed in newer commits are not listed as open again.
