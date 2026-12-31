# TOMB Roadmap to 1.0.0

The technical baseline for this roadmap is [code at 49d45d1](https://github.com/achlys75/tomb/commit/49d45d17ac0773edc069cb52ae3eed22a9369a29). The target version is 1.0.0. Version numbers are planning targets, not existing tags or releases.

## Versioning scheme

- Major version `X.0.0`: a completed product milestone or breaking changes. 1.0.0 combines the planned feature set and production acceptance.
- Minor version `X.Y.0`: a new feature package.
- Patch version `X.Y.Z`: bug, security, and data integrity fixes without a new feature package.
- Test versions continue to follow the project rule with an odd patch number and a beta suffix. Git tags and releases are created only after explicit approval.

## Django strategy

Django 6.1.4 is the current stable release. Django 6.2 LTS is still in development, with the final release planned for April 2027 according to the official roadmap ([Django download](https://www.djangoproject.com/download/), [Django 6.2 roadmap](https://www.djangoproject.com/download/6.2/roadmap/)).

- From 0.2.0 onward, use the current stable Django 6.1.x release and pin it with a lock file. The requirement range will be `Django>=6.1,<6.2`.
- Django 5.2 LTS is no longer the target.
- The later migration to Django 6.2 LTS is a separate work package and is independent of TOMB 1.0.0. It is neither a prerequisite nor part of that release.

## DEBUG and test versions

- Official versions always use `DEBUG=False`, regardless of whether the patch number is even or odd.
- Prereleases do not need `DEBUG=True`. Automated tests and staging systems should also run with `DEBUG=False`, logging, and error reports.
- `DEBUG=True` is permitted only temporarily for diagnostics on a local or isolated test installation that is not publicly accessible.
- The setting is never derived automatically from the version number. A test version such as `0.1.1-beta.1` may use `DEBUG=True` on the isolated test instance. Official versions such as `0.1.1` and `0.1.2` always use `DEBUG=False`.
- Django warns that detailed debug error pages expose environment information ([Django settings](https://docs.djangoproject.com/en/6.1/ref/settings/)).

## 0.1.x: Stabilization patch releases

Stabilization work will be delivered as 0.1.1, 0.1.2, and further patch releases. Their order within this patch series follows risk and potential data loss.

- Add an empty option for “All genres” to the genre filter, visible login errors, and the correct template name for password reset ([media_list.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/catalog/media_list.html), [login.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/registration/login.html)).
- Use `%Y-%m-%d` and `type="date"` for date fields, reject negative numbers, and enforce `due_date >= loan_date` ([forms.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/forms.py)).
- Display a purchase price of `0.00` and allow overdue loans to be returned ([media_detail.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/catalog/media_detail.html)).
- Reject invalid media IDs when linking external matches. Full validation of external sources, IDs, and URLs remains a separate work package ([views.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/views.py)).
- Connect genre deletion to the existing confirmation page. The genre tree currently sends a direct POST ([_genre_tree.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/catalog/_genre_tree.html)).
- Disable `DEBUG` by default, remove the secret key fallback, add secure cookie and HTTPS settings, and restrict `.env` permissions ([settings.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/tomb/settings.py)).
- Save media and detail data transactionally. Add constraints for root genres, item cycles, and loan periods. Secure the duplicate merge in migration `0006` for new installations ([models.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/models.py)).
- Repair `venv` paths, stash behavior, `pg_dump`, the Gunicorn stop, and controlled dependency updates in installation and update scripts ([update.sh](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/scripts/update.sh)).

Version 0.1.3 bundles the critical hotfixes: preserve genre selections during media edits and type changes, control genre deletion with `PROTECT`, prevent genre cycles in forms, the ORM, and PostgreSQL, restrict genre management to staff, make `reset_genres` atomic, preserve completed loan returns, use local return dates, and reject invalid filters. Installation, update, and restoration documentation is hardened at the same time.

This hotfix release does not include custom root-genre mappings, fine-grained global genre permissions, external reference validation, seed translation protection, login rate limiting, recursive item editing, or the Django 6.1 upgrade.

Acceptance: Update and backup restore succeed on a PostgreSQL test system. Automated tests and German and English browser round trips for media and genres pass. Invalid input causes neither data loss nor a server error.

## 0.1.4: Operations and integrity hardening, in preparation

Version 0.1.4 remains on Django 5.2 like the other 0.1.x releases. The Django
6.1 upgrade remains planned for 0.2.0. Version 0.1.4 includes these fixes:

- Resolve the annotated target tag after `git fetch` but before backup and
  working-tree changes, then check out exactly that commit with fast-forward.
  `flock`, two confirmations, consistent `pg_dump` snapshots with commit
  metadata, and requirements installation plus `pip check` on every rerun
  harden updates.
- Change restore guidance to use a fresh target database, matching
  `SOURCE_COMMIT`, `ON_ERROR_STOP=1`, `psql --single-transaction`, and `pipefail`.
- Support systemd user services on Uberspace 8 in installation and updates.
  Supervisord and PID remain explicit legacy fallbacks only.
- Provide a readiness endpoint with a database check, HTTPS exemption, and
  `Cache-Control: no-store` on every response, including HTTP 405.
- Serialize genre and item hierarchy changes with transaction-scoped PostgreSQL
  advisory locks in statement triggers. Acquire these locks before row and
  foreign-key locks so concurrent transactions cause neither deadlocks nor
  cycles.
- Prevent contradictory loan states through model validation, a database
  constraint, and `check_integrity`.

Acceptance: The complete suite, a fresh installation, and upgrades directly
from 0.1.2 and 0.1.3 pass on Django 5.2 and PostgreSQL 18. Concurrency tests
finish without deadlocks or cycles. With an advanced `main`, `TARGET_TAG`
still installs exactly the tag commit. Wrong or
non-annotated tags and missing fast-forward ancestry leave the installation
unchanged. Rerunning repairs an interrupted requirements installation. systemd,
HTTPS redirect, database outage, and readiness are tested for real, including
`Cache-Control: no-store` on HTTP 405. Backup and restore succeed in a fresh
database with identical data. German and English browser round trips pass. The
tag and stable release are created only after successful acceptance and explicit
approval.

The permissions, reference validation, login protection, item editing, and
Django topics planned under 0.2.0 remain outside 0.1.4.

## 0.2.0: Permissions, current Django, and quality assurance

- Introduce permissions for global genres: view, create, change, and delete. Deletion shows the impact on child genres and media assignments beforehand.
- Allow custom root genres to be assigned to media types and validate allowed genre assignments on the server.
- Validate external sources, IDs, and URL schemes, preserve individual genre translations during seeding, and rate-limit failed login attempts.
- Render items recursively with direct edit and delete controls.
- Upgrade to the current stable Django 6.1.x release and introduce a lock file. Replace the deprecated `CheckConstraint` argument `check` with `condition`.
- Build automated PostgreSQL tests for migrations, fresh installation, upgrades, forms, loans, permissions, ownership separation, and transactions.
- Add browser tests for the genre filter, login, media forms, and recursive items.
- Set up CI for every pull request and version JavaScript dependencies while serving them locally where possible ([base.html](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/templates/base.html)).
- Clarify the license and copyright holder before creating a `LICENSE` file with the complete license text.

Acceptance: CI passes. Users without genre permission cannot change global genres. Fresh installations and upgrades pass the same tests.

## 0.3.0: User administration and media/genre import/export

- Provide multiple user accounts with a dedicated administration view for creating and deactivating accounts and assigning roles. Django Auth and Admin remain the technical foundation, but operation should not require the Django admin interface.
- Add password and email management with current-password verification or email confirmation.
- Test ownership separation and permissions with at least two user accounts.
- Add media export and import as CSV and JSON with field mapping, preview, duplicate detection, and error reports.
- Import and export the complete genre list as CSV and JSON as well. Include the English canonical name, parent relationship, and all `GenreTranslation` entries.
- Genre export contains the global list without personal media data. Genre import changes global data and therefore requires a separate import permission.
- Genre import shows the tree structure and translations in a preview. Duplicates and conflicts require explicit resolution. New genres continue to require English and German names.

Acceptance: An administrator can create and deactivate a second account without using the Django admin interface. Users see only their own media. Media and the genre list complete export and reimport without unintended duplicates. Genre trees, parent relationships, and translations are preserved. Unauthorized users cannot change the global genre list.

## 0.4.0: Controlled imports from external databases

- Expand the existing external search from reference linking and synchronization to a complete media import ([urls.py](https://github.com/achlys75/tomb/blob/49d45d17ac0773edc069cb52ae3eed22a9369a29/catalog/urls.py)).
- Use the same import process with preview, field mapping, duplicate detection, and error reports for RPGGeek, BGG, Discogs, and additional sources.
- Review API access and terms of use separately for each source.

Acceptance: An external match becomes a medium only after visible confirmation. Existing media are not overwritten or duplicated without control.

## 0.5.0: PDF import and additional file imports

- Build PDF import after CSV import.
- Provide OCR, page preview, and manual confirmation before saving.
- Connect additional file and database importers to the same controlled import process.

Acceptance: Faulty or ambiguous PDF content is presented for review and never imported silently.

## 0.6.0: Major UI overhaul

- Create a consistent design system with reusable forms, tables, dialogs, and error messages.
- Rework the media list and forms first, followed by the detail view and administration.
- Continuously verify responsive layout, keyboard operation, and accessible interactions.

Acceptance: The UI uses consistent interactions and remains fully usable on small displays.

## 0.7.0: API and PWA

- Build a versioned API with the same ownership and permission checks as the web application.
- Add authentication for mobile clients and a sync and conflict strategy for offline changes.
- Build a progressive web app as the first mobile client on this API.

Acceptance: API tests with at least two users confirm data separation. The PWA does not access the database directly. Offline conflicts are resolved visibly.

## 0.8.0: AI integration

- Introduce AI only after API and PWA.
- Require a privacy concept and explicit data approval before every external transfer.
- Initial use cases: metadata suggestions, duplicate detection, and import mapping.
- Never allow AI to overwrite existing values automatically.

Acceptance: No medium is changed by AI without user confirmation. Transferred data is visible before transmission.

## 0.9.0: Android beta

- Develop a native Android app as a beta based on the stable API and PWA experience.
- Fully test mobile authentication, sync, and offline conflicts.

Acceptance: The Android app does not access the database directly. Permissions and data separation match the web application. Offline conflicts are not silently overwritten.

## 0.10.0: Account security and tipareth.net

- Introduce 2FA and passkeys only after the preceding feature packages.
- Implement the tipareth.net integration afterward with clear roles and data approvals.

Acceptance: A compromised password alone is insufficient to take over an account. The network integration transmits only explicitly approved data.

## 1.0.0: Production readiness

- Move the Android app out of beta and update the complete documentation.
- Complete final reviews for security, privacy, permissions, imports and exports, accessibility, backup, and restore.
- Test the upgrade from 0.10.x to 1.0.0 with PostgreSQL, followed by a restore test.
- Document the Django version used at release time separately. TOMB 1.0.0 is not coupled to Django 6.2.

Release blockers are critical security vulnerabilities, data loss, failed restores, unresolved permission problems, and faulty genre import/export round trips. The `v1.0.0` tag will be created only after explicit approval.

## Django 6.2 migration independent of the TOMB version

- Prepare a separate update with `Django>=6.2,<6.3` after the final release of Django 6.2 LTS.
- Review dependencies, deprecations, migrations, and the complete test suite. Test backup and restore before the production upgrade.
- Assign the appropriate TOMB version only after the actual changes are known. The migration can happen before or after TOMB 1.0.0.

## Versioning after 1.0.0

- 1.0.x contains bug and security fixes only.
- 1.1.0 and later minor versions contain new features.
- 2.0.0 is intended for breaking changes or a new fundamental product milestone.
