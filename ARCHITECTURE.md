# How يومي is built

## The shape

```
android/app/src/main/assets/index.html   the whole UI (one page, no framework, no build step)
        │  same file, copied by tools/sync-web.py
        ├── index.html (repo root)        web app on GitHub Pages: iPhone, laptop
        └── Android app (WebView)         + native code for what a web page can't do
               Kotlin: alarms, notifications, widget, prayer times, file storage
```

There is **no server and no shared database**. Each phone keeps its own data, so more users never
means more load on anything we run. What can break at scale is variety (phone makers, Android
versions, odd data), which is what the tests and safeguards below are for.

The only things that receive traffic are static: GitHub Pages (the web app and `version.json`),
GitHub Releases (the APK), and PostHog (usage steps, a few requests per user per day).

## Data

One JSON document per device (shape in `defaults()` in index.html, currently `v: 5`).

- **Web:** `localStorage["yawmi"]`.
- **Android:** `files/data.json`, through `DataFile.kt`:
  - writes go to a temp file, are synced to disk, then renamed (never half-written);
  - the previous version is kept as `data.json.bak` and used if the main file is damaged;
  - a snapshot per day is kept for 7 days (`files/snapshots/`), restorable from Settings;
  - only a JSON object is ever written; if both files are unreadable, native code changes
    nothing and the app restores the newest snapshot.

**Who writes:** the page owns the document and saves it whole (debounced 500 ms). Native code
only makes additive changes (check an item, raise a count, record a wake time, finish a task)
and sends each one to the open page (`onNativeChange`), so the page's next save keeps it.

**Changing the shape:** add the field to `defaults()`, repair old or bad values in `normalize()`,
and add a case to `test_bad_data_never_crashes`. Never remove a field that old versions wrote
without migrating it there.

## Rules that must stay true

1. Prayer times are computed twice (JS for the screen, Kotlin for the alarm). Both are tested
   against the same reference values; change one, change both.
2. A day ends at 3 AM (`CUT` in JS, `Store.CUTOFF_HOUR` in Kotlin).
3. Weekdays are numbered like JavaScript: Sunday = 0 … Saturday = 6.
4. Nothing personal leaves the device. Usage statistics send only the events listed above `ev()` in the page, with short
   Latin words, numbers or yes/no, the platform, the app version and a random number per install. A new event needs a line in
   that list, in `tests/test_usage.py` and in `privacy.html`. The analytics switch turns all of it off.
5. Every alarm/reminder request code range is listed in `Scheduler.kt`; don't reuse one.

## Tests

| Where | What | Run |
|---|---|---|
| `tests/test_web.py` | the page in headless Chromium, as the web app and with a fake Android bridge: onboarding, every screen in both themes, bad and old data, import, count habits, native changes, failed saves, snapshot recovery, crash and error counts, update check, web copy in sync | `pip install pytest playwright && python -m playwright install chromium && pytest tests` |
| `tests/test_security.py` | hostile saved data, backups and scan results never run code; only the statistics service is contacted (Play build); pings carry nothing personal and stop when stats are off; only system entry points are exported | same as above |
| `tests/test_usage.py` | the usage steps: what is sent, nothing of the user's in it, off means off, Europe asked first, offline | same as above |
| `tests/test_old_phones.py` | the page opens on a WebView that was never updated (from Chrome 80) | same as above |
| `tests/test_upgrade.py` | someone who already uses version 22 opens this version: nothing of theirs is lost (`tests/saves/`, made by version 22 itself) | same as above |
| `android/app/src/test` | prayer times, schedules, day boundary, storage recovery and snapshots | `cd android && gradle testDebugUnitTest` |

Any JavaScript error during a web test fails it.

| Tool | What it does |
|---|---|
| `tools/smoke.sh`, `tools/alarm-check.sh` | on an Android emulator, for every pull request: the app opens; the Fajr alarm rings and can be stopped over a PIN lock, with permissions missing, and next to other reminders |
| `tools/upgrade-check.sh` | on an emulator, for every pull request: this version is installed over version 22; data, code and permissions stay, and Fajr rings without the app being opened |
| `tools/make-upgrade-saves.py` | the saves in `tests/saves/`; run it on each released version |
| `tools/build-preview.py OUT.html` | the public preview page: the real page in one file, with a pretend phone |
| `tools/make-places.py` | the PLACES list (needs `geonamescache`) |
| `tools/make-places-test.py` | the rows that `PrayerTimesTest.kt` compares with the page |

Every push to a branch with an open pull request also builds `yawmi-preview`, an APK named «يومي تجربة»
that installs next to the real app (Actions → the run → Artifacts, kept 3 days).

## Two builds

| Build | File | Where | Updates |
|---|---|---|---|
| `github` | `yawmi.apk` | GitHub Releases | the app checks `version.json` and links to the new APK |
| `play` | `yawmi.aab` | Google Play | Play updates it; the app never points to an APK (Play policy) |

The only difference is `BuildConfig.SELF_UPDATE`, also passed to the page as `status.selfUpdate`.

## Releasing

Pushing to `main` only runs the tests (web, Kotlin unit tests, debug builds of both stores).
A release goes out only from a tag:

1. Change `android/app/src/main/assets/index.html`, then run `python3 tools/sync-web.py`.
2. Raise `versionCode` (and `versionName`) in `android/app/build.gradle.kts` and `APP_VERSION` in the page,
   and add the version's notes to `WHATS_NEW`.
3. If the web page changed, bump `CACHE` in `sw.js` so installed web apps pick it up.
4. Push to `main` and wait for the Tests run to pass.
5. `git tag v<versionCode> && git push origin v<versionCode>`. GitHub Actions tests again, builds and
   signs both builds, publishes release `v<versionCode>` (APK + AAB) and writes `version.json`.
   A tag that doesn't match `versionCode`, or a version already released, fails instead.
   Without a tag push (e.g. from a Claude session, which can't push tags): Actions → "Build Android app"
   → Run workflow on `main` does the same; the release creates the tag.
6. Google Play: a new personal account needs a closed test (12+ testers, 14 days) before production;
   after that, upload `yawmi.aab` to testing first, then production with a
   staged rollout (10% → 50% → 100%), watching crashes between steps.

## The signing key

`android/app/yawmi.jks.enc` is the key, encrypted with the `SIGNING_PASSWORD` repository secret.
Losing either one means no update can ever reach existing installs, so keep an offline copy of
both. On Google Play, enroll in Play App Signing and **upload this existing key** as the app
signing key, so people who installed the GitHub APK can move to the Play version without
uninstalling (and losing their data).
