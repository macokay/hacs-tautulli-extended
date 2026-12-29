<p align="center">
  <img src="custom_components/tautulli_extended/brand/icon.png" alt="Tautulli Extended" width="120" />
</p>

<h1 align="center">Tautulli Extended</h1>

<p align="center">
  Detailed Plex media server statistics in Home Assistant — library counts, active streams with media type detection, and play counts over multiple time ranges.
</p>

<p align="center">
  <a href="https://www.home-assistant.io/integrations/marketplace/">
    <img src="https://img.shields.io/badge/Marketplace-Custom-41BDF5.svg" alt="Home Assistant Marketplace: custom repository" />
  </a>
  <a href="https://github.com/macokay/hacs-tautulli-extended/releases">
    <img src="https://img.shields.io/github/v/release/macokay/hacs-tautulli-extended" alt="GitHub release" />
  </a>
  <a href="https://github.com/macokay/hacs-tautulli-extended/blob/main/LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License" />
  </a>
</p>

<p align="center">
  <a href="https://www.buymeacoffee.com/macokay">
    <img src="https://img.shields.io/badge/Buy%20Me%20A%20Coffee-%23FFDD00.svg?logo=buy-me-a-coffee&logoColor=black" alt="Buy Me A Coffee" />
  </a>
</p>

---

## Features

- **Total movies** across all Plex movie libraries (auto-summed)
- **Total TV shows** across all Plex show libraries (show count, not seasons or episodes)
- **Active streams** — live count of concurrent streams
- **Active stream type** — shows whether active streams are Movie, TV Show, Mixed, or Idle
- **Streams last 7 days / 30 days / 1 year / this year** with daily breakdown (total)
- **Movie streams** and **Series streams** broken out separately for each period (optional sensors, disabled by default)
- **Latest movie** and **latest series** added to Plex (optional sensors, disabled by default)
- Library counts persist via cache when Plex is offline — sensors won't drop to zero
- GUI config flow — no YAML needed
- Entity names in Danish or English, chosen when you add the integration or later under **Reconfigure**. The device is made by "Mac O Kay"
- Reconfigure the URL or API key later without removing the integration
- Streams and libraries update every 60 seconds; play history and recently added every 15 minutes, and at midnight

---

## Requirements

| Requirement | Version / Details |
|---|---|
| Home Assistant | 2024.11 or newer |
| Tautulli | Running instance with API access enabled |
| Tautulli API key | Found in **Tautulli → Settings → Web Interface → API key** |

---

<!-- ha-marketplace:exclude-start -->
## Installation

### Via the Marketplace

1. In Home Assistant, go to **Settings → Marketplace**.
2. Search for **Tautulli Extended**. Home Assistant asks you to connect a GitHub account the first time.
3. Open **Tautulli Extended** and select **Install**.
4. Restart Home Assistant.

Not in the search results? Select **Add from link** in the upper right corner, enter
`https://github.com/macokay/hacs-tautulli-extended` and select **Add**.

Before Home Assistant 2026.11 the Marketplace was called HACS. On those versions, the same address was added
under **Custom repositories** as an **Integration**.

### Manual

1. Download the latest release from [GitHub Releases](https://github.com/macokay/hacs-tautulli-extended/releases).
2. Copy the `custom_components/tautulli_extended` folder to your `config/custom_components/` directory.
3. Restart Home Assistant.

---
<!-- ha-marketplace:exclude-end -->

## Configuration

1. Go to **Settings → Devices & Services → Add Integration**.
2. Search for **Tautulli Extended**.
3. Enter the required fields:

| Field | Description |
|---|---|
| Tautulli URL | Base URL of your Tautulli instance (e.g. `http://192.168.1.100:8181`) |
| API key | Your Tautulli API key |
| Language of entity names | Danish or English. Preselected from the language of Home Assistant |

The integration tests the connection against the Tautulli API before saving.

To change the URL or API key later, open the integration under **Settings → Devices & Services**, choose the three-dot menu (⋮) and **Reconfigure**. Leave the API key empty to keep the current one. The sensors keep their history.

### Compared with the built-in Tautulli integration

Home Assistant's own Tautulli integration reports live activity, bandwidth, top users and details per stream. Tautulli Extended adds library totals and play counts over 7 days, 30 days, one year and this year, with a daily breakdown. They can run side by side.

---

## Data

### Entities

| Name | Entity ID | Type | Default | Description |
|---|---|---|---|---|
| Total Movies | `sensor.tautulli_extended_total_movies` | `int` | Enabled | Total movies across all movie libraries |
| Total TV Shows | `sensor.tautulli_extended_total_tv_shows` | `int` | Enabled | Total TV shows (not seasons or episodes) |
| Active Streams | `sensor.tautulli_extended_active_streams` | `int` | Enabled | Number of currently active streams |
| Active Stream Type | `sensor.tautulli_extended_active_stream_type` | `string` | Enabled | Movie, TV Show, Mixed, or Idle |
| Streams (7 Days) | `sensor.tautulli_extended_streams_7_days` | `int` | Enabled | Total play count over the last 7 days |
| Streams (30 Days) | `sensor.tautulli_extended_streams_30_days` | `int` | Enabled | Total play count over the last 30 days |
| Streams (1 Year) | `sensor.tautulli_extended_streams_1_year` | `int` | Enabled | Total play count over the last 365 days |
| Streams (This Year) | `sensor.tautulli_extended_streams_this_year` | `int` | Enabled | Total play count since January 1st |
| Movie Streams (7 Days) | `sensor.tautulli_extended_movie_streams_7_days` | `int` | Disabled | Movie play count over the last 7 days |
| Movie Streams (30 Days) | `sensor.tautulli_extended_movie_streams_30_days` | `int` | Disabled | Movie play count over the last 30 days |
| Movie Streams (1 Year) | `sensor.tautulli_extended_movie_streams_1_year` | `int` | Disabled | Movie play count over the last 365 days |
| Movie Streams (This Year) | `sensor.tautulli_extended_movie_streams_this_year` | `int` | Disabled | Movie play count since January 1st |
| Series Streams (7 Days) | `sensor.tautulli_extended_series_streams_7_days` | `int` | Disabled | Series episode play count over the last 7 days |
| Series Streams (30 Days) | `sensor.tautulli_extended_series_streams_30_days` | `int` | Disabled | Series episode play count over the last 30 days |
| Series Streams (1 Year) | `sensor.tautulli_extended_series_streams_1_year` | `int` | Disabled | Series episode play count over the last 365 days |
| Series Streams (This Year) | `sensor.tautulli_extended_series_streams_this_year` | `int` | Disabled | Series episode play count since January 1st |
| Latest Movie | `sensor.tautulli_extended_latest_movie` | `string` | Disabled | Title of the movie added to Plex last |
| Latest Series | `sensor.tautulli_extended_latest_series` | `string` | Disabled | Series content added to Plex last: `Show - S01E02`, `Show - Season 2` or the series title, depending on how Plex groups it |

The entity IDs above are for a new install with English names. The ID is made when a sensor is first created, so it follows the language that was chosen then, and it does not change later. An install made with an older version can show `sensor.tautulli_…` without `extended`.

Disabled sensors can be enabled individually in **Settings → Devices & Services → Tautulli Extended → entities**.

### Attributes

| Attribute | Available on | Description |
|---|---|---|
| `sessions` | `active_streams`, `active_stream_type` | List of active sessions with `user`, `title`, `media_type`, `player`, `state`, `progress_percent` |
| `movie_streams` | `active_streams`, `active_stream_type` | Count of active movie streams |
| `episode_streams` | `active_streams`, `active_stream_type` | Count of active TV streams |
| `libraries` | `total_movies`, `total_tv_shows` | Count breakdown per library name |
| `daily` | All stream count sensors | Date-keyed breakdown of daily play counts |
| `title`, `year`, `added_at`, `media_type` | `latest_movie`, `latest_series` | What was added, and when. Posters are not included, since the image address would contain the API key |
| `show`, `season`, `episode` | `latest_series` | Set when the item is a season or an episode |

### Update interval

Libraries and active streams are fetched every 60 seconds. The year of play history behind the stream counts and the latest additions are fetched every 15 minutes, since they change slowly. Both are also fetched as soon as the date changes.

---

## Updating

**Via the Marketplace:** Home Assistant shows new versions under **Settings → Updates**.

**Manual:** Replace the `custom_components/tautulli_extended` folder with the new version and restart Home Assistant.

---

## Known Limitations

- Library counts update when Tautulli scans libraries — not instantly when new media is added
- Play counts and the latest additions update every 15 minutes, not every minute
- The latest additions come from Plex through Tautulli. While Plex is offline the sensors keep their last known value, and show `unknown` if Home Assistant started while it was offline
- Play counts depend on Tautulli's recorded history — if Tautulli was recently installed, historical data may be incomplete

---

## Credits

- [Tautulli](https://tautulli.com/) — Plex monitoring and statistics application

---

## License

&copy; 2026 Mac O Kay. Licensed under the MIT License. See [LICENSE](LICENSE) for details.
