"""Sensors for Tautulli Extended."""

from __future__ import annotations

import asyncio
import logging
from datetime import timedelta

import aiohttp
from homeassistant.components.sensor import SensorEntity, SensorStateClass
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
    DataUpdateCoordinator,
    UpdateFailed,
)
from homeassistant.util import dt as dt_util

from .const import (
    DOMAIN,
    PLAYS_INTERVAL_SECONDS,
    SCAN_INTERVAL_SECONDS,
)

_LOGGER = logging.getLogger(__name__)
SCAN_INTERVAL = timedelta(seconds=SCAN_INTERVAL_SECONDS)


def _compute_stats(categories: list, daily: list) -> dict:
    """Compute 7d/30d/365d/this-year totals from a daily counts list."""
    year_start = f"{dt_util.now().year}-01-01"
    this_year_total = 0
    this_year_daily: dict = {}
    for date_str, total in zip(categories, daily, strict=True):
        if date_str >= year_start:
            this_year_total += total
            this_year_daily[date_str] = total

    return {
        "total_365d": sum(daily),
        "total_30d": sum(daily[-30:]) if len(daily) >= 30 else sum(daily),
        "total_7d": sum(daily[-7:]) if len(daily) >= 7 else sum(daily),
        "total_this_year": this_year_total,
        "daily_365d": dict(zip(categories, daily, strict=True)),
        "daily_30d": dict(zip(categories[-30:], daily[-30:], strict=True)),
        "daily_7d": dict(zip(categories[-7:], daily[-7:], strict=True)),
        "daily_this_year": this_year_daily,
    }


def _number(value) -> int | None:
    """Tautulli sends numbers as text, and empty text when there is none."""
    return int(value) if str(value or "").isdigit() else None


def _describe(item: dict) -> dict:
    """Turn a recently added item into a state and its attributes.

    Plex groups new series content, so the item can be an episode, a season or a
    whole series.
    """
    media_type = item.get("media_type")
    title = item.get("title") or "Unknown"
    show = season = episode = None
    if media_type == "episode":
        show = item.get("grandparent_title")
        season = _number(item.get("parent_media_index"))
        episode = _number(item.get("media_index"))
        name = f"{show} - {title}"
        if season is not None and episode is not None:
            name = f"{show} - S{season:02}E{episode:02}"
    elif media_type == "season":
        show = item.get("parent_title")
        season = _number(item.get("media_index"))
        name = f"{show} - {title}"
    else:
        name = title
    added = _number(item.get("added_at"))
    attributes = {
        "title": title,
        "year": _number(item.get("year")),
        "added_at": dt_util.utc_from_timestamp(added).isoformat() if added else None,
        "media_type": media_type,
    }
    if show:
        attributes |= {"show": show, "season": season, "episode": episode}
    # A state can hold at most 255 characters
    return {"state": name[:255], "attributes": attributes}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Tautulli Extended sensors from config entry."""
    coordinator: TautulliCoordinator = hass.data[DOMAIN][entry.entry_id]

    async_add_entities(
        [
            TautulliTotalMoviesSensor(coordinator, entry),
            TautulliTotalShowsSensor(coordinator, entry),
            TautulliActiveStreamsSensor(coordinator, entry),
            TautulliActiveStreamTypeSensor(coordinator, entry),
            TautulliStreams7dSensor(coordinator, entry),
            TautulliStreams30dSensor(coordinator, entry),
            TautulliStreams365dSensor(coordinator, entry),
            TautulliStreamsThisYearSensor(coordinator, entry),
            # Optional per-media-type stream sensors (disabled by default)
            TautulliMovieStreams7dSensor(coordinator, entry),
            TautulliMovieStreams30dSensor(coordinator, entry),
            TautulliMovieStreams365dSensor(coordinator, entry),
            TautulliMovieStreamsThisYearSensor(coordinator, entry),
            TautulliSeriesStreams7dSensor(coordinator, entry),
            TautulliSeriesStreams30dSensor(coordinator, entry),
            TautulliSeriesStreams365dSensor(coordinator, entry),
            TautulliSeriesStreamsThisYearSensor(coordinator, entry),
            # Recently added (disabled by default)
            TautulliLatestMovieSensor(coordinator, entry),
            TautulliLatestSeriesSensor(coordinator, entry),
        ]
    )


class TautulliCoordinator(DataUpdateCoordinator):
    """Coordinator that fetches data from the Tautulli API."""

    def __init__(self, hass: HomeAssistant, url: str, api_key: str) -> None:
        """Initialize the coordinator."""
        super().__init__(
            hass, _LOGGER, name="Tautulli Extended", update_interval=SCAN_INTERVAL
        )
        self.names: dict[str, str] = {}
        self._url = url
        self._api_key = api_key
        self._session = async_get_clientsession(hass)
        self._library_cache: dict = {}
        self._plays: dict | None = None
        self._plays_fetched = None
        self._plays_date = None
        self._latest: dict[str, dict | None] = {"movie": None, "series": None}

    async def _api_call(self, cmd: str, params: dict | None = None) -> dict:
        """Make a single API call to Tautulli."""
        request_params = {"apikey": self._api_key, "cmd": cmd}
        if params:
            request_params.update(params)
        resp = await self._session.get(
            f"{self._url}/api/v2",
            params=request_params,
            timeout=aiohttp.ClientTimeout(total=15),
        )
        resp.raise_for_status()
        data = await resp.json(content_type=None)
        if data.get("response", {}).get("result") != "success":
            raise UpdateFailed(
                f"Tautulli API error for {cmd}: "
                f"{data.get('response', {}).get('message', 'Unknown error')}"
            )
        return data["response"]["data"]

    async def _latest_added(self, media_type: str) -> dict | None:
        """Return the newest item of this type in Plex, or None if unavailable.

        Tautulli asks Plex for this, so it can fail or come back empty while Plex
        is offline. That must not make the other sensors unavailable.
        """
        try:
            data = await self._api_call(
                "get_recently_added", {"count": "1", "media_type": media_type}
            )
        except (aiohttp.ClientError, TimeoutError, ValueError, UpdateFailed) as err:
            _LOGGER.debug(
                "Could not fetch the latest %s: %s", media_type, type(err).__name__
            )
            return None
        items = data.get("recently_added") or []
        return _describe(items[0]) if items else None

    async def _async_update_data(self) -> dict:
        """Fetch latest data from the Tautulli API."""
        # A year of play history changes slowly and is the heaviest call, so it
        # is fetched every PLAYS_INTERVAL_SECONDS, and at once when the date
        # changes, so the totals never describe the previous day. What was added
        # recently follows the same pace. Streams and libraries are fetched on
        # every update.
        now = dt_util.utcnow()
        today = dt_util.now().date()
        plays_due = (
            self._plays is None
            or self._plays_fetched is None
            or self._plays_date != today
            or now - self._plays_fetched >= timedelta(seconds=PLAYS_INTERVAL_SECONDS)
        )
        calls = [self._api_call("get_libraries"), self._api_call("get_activity")]
        if plays_due:
            calls.append(self._api_call("get_plays_by_date", {"time_range": "365"}))
            calls.append(self._latest_added("movie"))
            calls.append(self._latest_added("show"))
        try:
            fetched = await asyncio.gather(*calls)
        except (aiohttp.ClientError, TimeoutError) as err:
            # The text of an aiohttp error holds the URL, and the URL holds the API key
            reason = (
                f"HTTP {err.status}"
                if isinstance(err, aiohttp.ClientResponseError)
                else type(err).__name__
            )
            raise UpdateFailed(f"Error communicating with Tautulli: {reason}") from None

        libraries, activity = fetched[0], fetched[1]
        if plays_due:
            self._plays = fetched[2]
            self._plays_fetched = now
            self._plays_date = today
            for kind, item in (("movie", fetched[3]), ("series", fetched[4])):
                # Keep the last known item while Plex cannot be reached
                if item:
                    self._latest[kind] = item
        plays = self._plays

        # Libraries — build type map + fall back to cache when Plex is offline
        total_movies = 0
        total_shows = 0
        movie_libraries: dict = {}
        show_libraries: dict = {}

        for lib in libraries:
            section_type = lib.get("section_type", "")
            name = lib.get("section_name", "Unknown")
            count = int(lib.get("count", 0))
            if section_type == "movie":
                total_movies += count
                movie_libraries[name] = count
            elif section_type == "show":
                total_shows += count
                show_libraries[name] = count

        if total_movies == 0 and self._library_cache.get("total_movies", 0) > 0:
            total_movies = self._library_cache["total_movies"]
            movie_libraries = self._library_cache.get("movie_libraries", {})
        if total_shows == 0 and self._library_cache.get("total_shows", 0) > 0:
            total_shows = self._library_cache["total_shows"]
            show_libraries = self._library_cache.get("show_libraries", {})

        if total_movies > 0 or total_shows > 0:
            self._library_cache = {
                "total_movies": total_movies,
                "movie_libraries": movie_libraries,
                "total_shows": total_shows,
                "show_libraries": show_libraries,
            }

        # Activity
        stream_count = int(activity.get("stream_count", 0))
        sessions = []
        for s in activity.get("sessions", []):
            sessions.append(
                {
                    "user": s.get("user", "Unknown"),
                    "title": s.get("full_title", "Unknown"),
                    "media_type": s.get("media_type", "Unknown"),
                    "player": s.get("player", "Unknown"),
                    "state": s.get("state", "Unknown"),
                    "progress_percent": s.get("progress_percent", "0"),
                }
            )

        movie_streams = sum(1 for s in sessions if s["media_type"] == "movie")
        episode_streams = sum(1 for s in sessions if s["media_type"] == "episode")

        if stream_count == 0:
            stream_type = "Idle"
        elif movie_streams > 0 and episode_streams > 0:
            stream_type = "Mixed"
        elif movie_streams > 0:
            stream_type = "Movie"
        elif episode_streams > 0:
            stream_type = "TV Show"
        else:
            stream_type = "Other"

        # Plays by date — Tautulli uses fixed English series names regardless of library names.
        # 'Total' is the sum of all others — skip it to avoid double-counting.
        _MOVIE_SERIES = {"Movies"}
        _EPISODE_SERIES = {"TV", "TV Shows"}
        categories = plays.get("categories", [])
        daily_all = [0] * len(categories)
        daily_movie = [0] * len(categories)
        daily_episode = [0] * len(categories)

        for s in plays.get("series", []):
            name = s.get("name", "")
            if name == "Total":
                continue
            for i, c in enumerate(s.get("data", [])):
                v = int(c)
                daily_all[i] += v
                if name in _MOVIE_SERIES:
                    daily_movie[i] += v
                elif name in _EPISODE_SERIES:
                    daily_episode[i] += v

        p = _compute_stats(categories, daily_all)
        mp = _compute_stats(categories, daily_movie)
        ep = _compute_stats(categories, daily_episode)

        return {
            "total_movies": total_movies,
            "total_shows": total_shows,
            "movie_libraries": movie_libraries,
            "show_libraries": show_libraries,
            "stream_count": stream_count,
            "sessions": sessions,
            "stream_type": stream_type,
            "movie_streams": movie_streams,
            "episode_streams": episode_streams,
            "streams_7d": p["total_7d"],
            "streams_30d": p["total_30d"],
            "streams_365d": p["total_365d"],
            "streams_this_year": p["total_this_year"],
            "daily_breakdown_7d": p["daily_7d"],
            "daily_breakdown_30d": p["daily_30d"],
            "daily_breakdown_365d": p["daily_365d"],
            "daily_breakdown_this_year": p["daily_this_year"],
            "movie_streams_7d": mp["total_7d"],
            "movie_streams_30d": mp["total_30d"],
            "movie_streams_365d": mp["total_365d"],
            "movie_streams_this_year": mp["total_this_year"],
            "episode_streams_7d": ep["total_7d"],
            "episode_streams_30d": ep["total_30d"],
            "episode_streams_365d": ep["total_365d"],
            "episode_streams_this_year": ep["total_this_year"],
            "latest_movie": self._latest["movie"],
            "latest_series": self._latest["series"],
        }


class TautulliBaseSensor(CoordinatorEntity, SensorEntity):
    """Base class for Tautulli sensors."""

    _attr_has_entity_name = True
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: TautulliCoordinator, entry: ConfigEntry) -> None:
        """Initialize the sensor."""
        super().__init__(coordinator)
        self._entry = entry

    @property
    def name(self) -> str:
        """Return the name in the language chosen for this integration."""
        return self.coordinator.names[
            f"component.{DOMAIN}.entity.sensor.{self.translation_key}.name"
        ]

    @property
    def device_info(self):
        """Return device info."""
        return {
            "identifiers": {(DOMAIN, self._entry.entry_id)},
            "name": "Tautulli Extended",
            "manufacturer": "Mac O Kay",
            "entry_type": "service",
        }


# --- Library sensors ---


class TautulliTotalMoviesSensor(TautulliBaseSensor):
    _attr_translation_key = "total_movies"
    _attr_icon = "mdi:filmstrip"
    _attr_native_unit_of_measurement = "movies"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_total_movies"

    @property
    def native_value(self):
        return self.coordinator.data.get("total_movies")

    @property
    def extra_state_attributes(self):
        return {"libraries": self.coordinator.data.get("movie_libraries", {})}


class TautulliTotalShowsSensor(TautulliBaseSensor):
    _attr_translation_key = "total_shows"
    _attr_icon = "mdi:television-classic"
    _attr_native_unit_of_measurement = "shows"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_total_shows"

    @property
    def native_value(self):
        return self.coordinator.data.get("total_shows")

    @property
    def extra_state_attributes(self):
        return {"libraries": self.coordinator.data.get("show_libraries", {})}


# --- Activity sensors ---


class TautulliActiveStreamsSensor(TautulliBaseSensor):
    _attr_translation_key = "active_streams"
    _attr_icon = "mdi:play-network"
    _attr_native_unit_of_measurement = "streams"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_active_streams"

    @property
    def native_value(self):
        return self.coordinator.data.get("stream_count")

    @property
    def extra_state_attributes(self):
        return {
            "sessions": self.coordinator.data.get("sessions", []),
            "movie_streams": self.coordinator.data.get("movie_streams", 0),
            "episode_streams": self.coordinator.data.get("episode_streams", 0),
        }


class TautulliActiveStreamTypeSensor(TautulliBaseSensor):
    _attr_translation_key = "active_stream_type"
    _attr_icon = "mdi:filmstrip-box-multiple"
    _attr_state_class = None

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_active_stream_type"

    @property
    def native_value(self):
        return self.coordinator.data.get("stream_type", "Idle")

    @property
    def extra_state_attributes(self):
        return {
            "movie_streams": self.coordinator.data.get("movie_streams", 0),
            "episode_streams": self.coordinator.data.get("episode_streams", 0),
            "sessions": self.coordinator.data.get("sessions", []),
        }


# --- Total stream stats ---


class TautulliStreams7dSensor(TautulliBaseSensor):
    _attr_translation_key = "streams_7d"
    _attr_icon = "mdi:chart-bar"
    _attr_native_unit_of_measurement = "plays"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_streams_7d"

    @property
    def native_value(self):
        return self.coordinator.data.get("streams_7d")

    @property
    def extra_state_attributes(self):
        return {"daily": self.coordinator.data.get("daily_breakdown_7d", {})}


class TautulliStreams30dSensor(TautulliBaseSensor):
    _attr_translation_key = "streams_30d"
    _attr_icon = "mdi:chart-bar"
    _attr_native_unit_of_measurement = "plays"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_streams_30d"

    @property
    def native_value(self):
        return self.coordinator.data.get("streams_30d")

    @property
    def extra_state_attributes(self):
        return {"daily": self.coordinator.data.get("daily_breakdown_30d", {})}


class TautulliStreams365dSensor(TautulliBaseSensor):
    _attr_translation_key = "streams_365d"
    _attr_icon = "mdi:chart-bar"
    _attr_native_unit_of_measurement = "plays"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_streams_365d"

    @property
    def native_value(self):
        return self.coordinator.data.get("streams_365d")

    @property
    def extra_state_attributes(self):
        return {"daily": self.coordinator.data.get("daily_breakdown_365d", {})}


class TautulliStreamsThisYearSensor(TautulliBaseSensor):
    _attr_translation_key = "streams_this_year"
    _attr_icon = "mdi:calendar-check"
    _attr_native_unit_of_measurement = "plays"

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_streams_this_year"

    @property
    def native_value(self):
        return self.coordinator.data.get("streams_this_year")

    @property
    def extra_state_attributes(self):
        return {"daily": self.coordinator.data.get("daily_breakdown_this_year", {})}


# --- Optional per-media-type stream sensors (disabled by default) ---


class _OptionalStreamSensor(TautulliBaseSensor):
    """Base for optional per-media-type stream sensors."""

    _attr_icon = "mdi:chart-bar"
    _attr_native_unit_of_measurement = "plays"
    _attr_entity_registry_enabled_default = False
    _data_key: str

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_{self._data_key}"

    @property
    def native_value(self):
        return self.coordinator.data.get(self._data_key)


class TautulliMovieStreams7dSensor(_OptionalStreamSensor):
    _attr_translation_key = "movie_streams_7d"
    _data_key = "movie_streams_7d"


class TautulliMovieStreams30dSensor(_OptionalStreamSensor):
    _attr_translation_key = "movie_streams_30d"
    _data_key = "movie_streams_30d"


class TautulliMovieStreams365dSensor(_OptionalStreamSensor):
    _attr_translation_key = "movie_streams_365d"
    _data_key = "movie_streams_365d"


class TautulliMovieStreamsThisYearSensor(_OptionalStreamSensor):
    _attr_translation_key = "movie_streams_this_year"
    _attr_icon = "mdi:calendar-check"
    _data_key = "movie_streams_this_year"


class TautulliSeriesStreams7dSensor(_OptionalStreamSensor):
    _attr_translation_key = "episode_streams_7d"
    _data_key = "episode_streams_7d"


class TautulliSeriesStreams30dSensor(_OptionalStreamSensor):
    _attr_translation_key = "episode_streams_30d"
    _data_key = "episode_streams_30d"


class TautulliSeriesStreams365dSensor(_OptionalStreamSensor):
    _attr_translation_key = "episode_streams_365d"
    _data_key = "episode_streams_365d"


class TautulliSeriesStreamsThisYearSensor(_OptionalStreamSensor):
    _attr_translation_key = "episode_streams_this_year"
    _attr_icon = "mdi:calendar-check"
    _data_key = "episode_streams_this_year"


# --- Recently added (disabled by default) ---


class _LatestSensor(TautulliBaseSensor):
    """Base for the sensors showing what was added to Plex last."""

    _attr_state_class = None
    _attr_entity_registry_enabled_default = False
    _data_key: str

    def __init__(self, coordinator, entry):
        super().__init__(coordinator, entry)
        self._attr_unique_id = f"{entry.entry_id}_{self._data_key}"

    @property
    def native_value(self):
        item = self.coordinator.data.get(self._data_key)
        return item["state"] if item else None

    @property
    def extra_state_attributes(self):
        item = self.coordinator.data.get(self._data_key)
        return item["attributes"] if item else {}


class TautulliLatestMovieSensor(_LatestSensor):
    _attr_translation_key = "latest_movie"
    _attr_icon = "mdi:movie-star"
    _data_key = "latest_movie"


class TautulliLatestSeriesSensor(_LatestSensor):
    _attr_translation_key = "latest_series"
    _attr_icon = "mdi:television-play"
    _data_key = "latest_series"
