# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/).

---

## [1.2.2.1] - 2026-12-29

### Fixed
- The `brand` folder of the integration holds only the PNG icon, as the Marketplace catalog requires

---

## [1.2.2.0] - 2026-12-21

### Added
- Sensors for the latest movie and the latest series content added to Plex (disabled by default)

### Changed
- The play history is also fetched as soon as the date changes, so the 7-day, 30-day and this-year totals no longer describe the previous day after midnight

### Fixed
- If Tautulli is down while Home Assistant starts, the integration now tries again by itself instead of staying without sensors until it is reloaded

### Security
- An HTTP error from Tautulli no longer writes the request address, which contains the API key, to the Home Assistant log

---

## [1.2.1.0] - 2026-12-20

### Added
- Reconfigure: change the Tautulli URL or API key from the integration card. An empty API key keeps the current one, and the sensors keep their history
- Choose Danish or English for the entity names when you add the integration, and change it later under Reconfigure. An existing install keeps its English names until you change it
- Tests and a workflow that runs them

### Changed
- The device manufacturer is "Mac O Kay" instead of "macokay"
- The sensor names come from `strings.json` and the translation files, so they can be translated and read the same in both languages
- The year of play history is fetched every 15 minutes instead of every minute, so the 7-day, 30-day and this-year totals can lag by up to 15 minutes around midnight. Streams and libraries still update every 60 seconds
- Minimum Home Assistant version is now 2024.11 (needed for reconfigure)
- README: entity IDs match what a new install gets, and the page explains how this differs from the built-in Tautulli integration

---

## [1.2.0] - 2026-06-04

### Fixed
- Movie and Series streams are now correct. Tautulli uses the fixed names `Movies` and `TV` for its series, not the names of your libraries, so the old lookup by library name never matched
- Streams (1 Year) no longer counts twice. The `Total` series was included in the sum, which doubled the number

---

## [1.1.9] - 2026-06-04

### Fixed
- Movie Streams and Series Streams show separate play counts per media type

---

## [1.1.8] - 2026-06-04

### Fixed
- The service info shows "by macokay" correctly, without a duplicate "by"

---

## [1.1.7] - 2026-06-04

### Added
- 8 optional sensors for movie and series streams (7 days, 30 days, 1 year, this year), disabled by default
- The service info shows "by macokay" on the device card

### Changed
- Total Movies and Total TV Shows keep their last known value when Plex is offline, instead of dropping to 0

---

## [1.1.6] - 2026-04-16

### Changed
- Release automation: the manifest version is bumped and a zip is attached to the release

---

## [1.1.5] - 2026-04-16

### Fixed
- Manifest key order (hassfest) and an invalid `icon` field in `hacs.json` (HACS validation)

---

## [1.1.4] - 2026-04-16

### Added
- HACS validation and hassfest workflows, and `integration_type: service` in the manifest

---

## [1.1.3] - 2026-04-16

### Changed
- Integration icon updated

---

## [1.1.2] - 2026-04-16

### Added
- Icon support for the HACS display

---

## [1.1.1] - 2026-04-09

### Changed
- Brand icon replaced: PNG removed, SVG added (`brand/icon.svg`)
- README restructured to standard template format — logo, badges, Buy Me A Coffee, structured sections
- Issue templates updated to standard format — added Actual behaviour section and log filter instructions
- `.gitignore` removed (managed by global gitignore)

---

## [1.1.0] - 2026-03-10

### Added
- Active Stream Type sensor — shows Movie, TV Show, Mixed, or Idle
- Streams (1 Year) sensor — total plays in the last 365 days
- Streams (This Year) sensor — total plays since January 1st
- Brand icon for integration UI

### Changed
- Active Streams sensor now focused on count; type info moved to dedicated sensor
- API call optimized: single 365-day request covers all time ranges

---

## [1.0.0] - 2026-03-10

### Added
- Initial release
- Total Movies sensor (auto-sums all movie libraries)
- Total TV Shows sensor (show count, not seasons/episodes)
- Active Streams sensor with per-stream attributes (user, title, media type, player, state, progress)
- Streams (7 Days) sensor with daily breakdown
- Streams (30 Days) sensor with daily breakdown
- Config flow with Tautulli URL + API key validation
- Danish and English translations
- 60-second update interval
