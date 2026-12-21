"""Setup, reconfiguration and polling of the Tautulli Extended integration."""

from datetime import timedelta
from pathlib import Path

from aiohttp import ClientResponseError, RequestInfo
from homeassistant.config_entries import SOURCE_RECONFIGURE, ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import entity_registry as er
from multidict import CIMultiDict, CIMultiDictProxy
from pytest_homeassistant_custom_component.common import MockConfigEntry
from yarl import URL as YarlURL

from custom_components.tautulli_extended.const import (
    CONF_API_KEY,
    CONF_LANGUAGE,
    CONF_URL,
    DOMAIN,
)
from custom_components.tautulli_extended.sensor import _describe

URL = "http://tautulli.test:8181"
OTHER_URL = "http://other.test:8181"
KEY = "old-key"
NEW_KEY = "new-key"

LIBRARIES = [
    {"section_type": "movie", "section_name": "Film", "count": "10"},
    {"section_type": "show", "section_name": "Serier", "count": "3"},
]
ACTIVITY = {"stream_count": "0", "sessions": []}
PLAYS = {
    "categories": [f"2026-12-{day:02d}" for day in range(1, 11)],
    "series": [
        {"name": "Movies", "data": [1] * 10},
        {"name": "TV", "data": [2] * 10},
        {"name": "Total", "data": [3] * 10},
    ],
}


MOVIE = {
    "media_type": "movie",
    "title": "Arrival",
    "year": "2016",
    "added_at": "1796380200",
}
SEASON = {
    "media_type": "season",
    "title": "Season 2",
    "parent_title": "Severance",
    "media_index": "2",
    "year": "",
    "added_at": "1796380200",
}
EPISODE = {
    "media_type": "episode",
    "title": "Hello, Ms. Cobel",
    "grandparent_title": "Severance",
    "parent_media_index": "2",
    "media_index": "1",
    "added_at": "1796380200",
}


def recently_added(key, media_type):
    return {
        "apikey": key,
        "cmd": "get_recently_added",
        "count": "1",
        "media_type": media_type,
    }


def ok(data):
    return {"response": {"result": "success", "data": data}}


def mock_tautulli(aioclient_mock, url=URL, key=KEY):
    """Answer every command the integration sends to this Tautulli."""
    commands = {
        "get_tautulli_info": {},
        "get_libraries": LIBRARIES,
        "get_activity": ACTIVITY,
    }
    for media_type, item in (("movie", MOVIE), ("show", SEASON)):
        aioclient_mock.get(
            f"{url}/api/v2",
            params=recently_added(key, media_type),
            json=ok({"recently_added": [item]}),
        )
    for cmd, data in commands.items():
        aioclient_mock.get(
            f"{url}/api/v2", params={"apikey": key, "cmd": cmd}, json=ok(data)
        )
    aioclient_mock.get(
        f"{url}/api/v2",
        params={"apikey": key, "cmd": "get_plays_by_date", "time_range": "365"},
        json=ok(PLAYS),
    )


def plays_calls(aioclient_mock):
    return sum(
        "cmd=get_plays_by_date" in str(call[1]) for call in aioclient_mock.mock_calls
    )


def make_entry(hass: HomeAssistant, url=URL, key=KEY):
    entry = MockConfigEntry(
        domain=DOMAIN, data={CONF_URL: url, CONF_API_KEY: key}, unique_id=url
    )
    entry.add_to_hass(hass)
    return entry


async def setup(hass, entry):
    await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()


def entity_ids(hass, entry):
    registry = er.async_get(hass)
    return {
        e.unique_id: e.entity_id
        for e in er.async_entries_for_config_entry(registry, entry.entry_id)
    }


async def start_reconfigure(hass, entry):
    return await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id},
    )


# --- setup ---


async def test_setup_creates_the_sensors(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)
    await setup(hass, entry)

    assert entry.state is ConfigEntryState.LOADED
    ids = entity_ids(hass, entry)
    assert hass.states.get(ids[f"{entry.entry_id}_total_movies"]).state == "10"
    assert hass.states.get(ids[f"{entry.entry_id}_total_shows"]).state == "3"
    assert hass.states.get(ids[f"{entry.entry_id}_streams_30d"]).state == "30"


async def test_new_installs_get_the_entity_ids_the_readme_lists(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)
    await setup(hass, entry)

    assert entity_ids(hass, entry)[f"{entry.entry_id}_total_movies"] == (
        "sensor.tautulli_extended_total_movies"
    )


async def test_readme_lists_every_entity_id(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)
    await setup(hass, entry)

    readme = (Path(__file__).parent.parent / "README.md").read_text()
    missing = [e for e in entity_ids(hass, entry).values() if f"`{e}`" not in readme]
    assert missing == []
    assert len(entity_ids(hass, entry)) == 18


# --- play history is fetched less often ---


async def test_play_history_is_fetched_every_15_minutes(hass, aioclient_mock, freezer):
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)
    await setup(hass, entry)
    coordinator = _coordinator(hass, entry)
    assert plays_calls(aioclient_mock) == 1

    freezer.tick(timedelta(minutes=14))
    await coordinator.async_refresh()
    assert plays_calls(aioclient_mock) == 1  # still cached

    freezer.tick(timedelta(minutes=1))
    await coordinator.async_refresh()
    assert plays_calls(aioclient_mock) == 2


async def test_streams_and_libraries_are_fetched_on_every_update(
    hass, aioclient_mock, freezer
):
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)
    await setup(hass, entry)
    coordinator = _coordinator(hass, entry)

    def count(cmd):
        return sum(f"cmd={cmd}" in str(call[1]) for call in aioclient_mock.mock_calls)

    freezer.tick(timedelta(minutes=1))
    await coordinator.async_refresh()
    assert count("get_activity") == 2
    assert count("get_libraries") == 2


async def test_cached_history_keeps_the_counts(hass, aioclient_mock, freezer):
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)
    await setup(hass, entry)
    coordinator = _coordinator(hass, entry)
    entity = entity_ids(hass, entry)[f"{entry.entry_id}_streams_7d"]
    before = hass.states.get(entity).state

    freezer.tick(timedelta(minutes=5))
    await coordinator.async_refresh()
    await hass.async_block_till_done()

    assert hass.states.get(entity).state == before == "21"


def _coordinator(hass, entry):
    """Find the coordinator behind the entry's sensors."""
    return hass.data[DOMAIN][entry.entry_id]


# --- reconfigure ---


async def test_reconfigure_to_a_new_url(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)
    mock_tautulli(aioclient_mock, OTHER_URL, NEW_KEY)
    entry = make_entry(hass)
    await setup(hass, entry)

    result = await start_reconfigure(hass, entry)
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "reconfigure"

    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: OTHER_URL + "/", CONF_API_KEY: NEW_KEY}
    )
    await hass.async_block_till_done()

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {
        CONF_URL: OTHER_URL,
        CONF_API_KEY: NEW_KEY,
        CONF_LANGUAGE: "en",
    }
    assert entry.unique_id == OTHER_URL
    assert entry.state is ConfigEntryState.LOADED


async def test_reconfigure_with_a_new_key_on_the_same_url(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)
    mock_tautulli(aioclient_mock, URL, NEW_KEY)
    entry = make_entry(hass)
    await setup(hass, entry)

    result = await start_reconfigure(hass, entry)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: URL, CONF_API_KEY: NEW_KEY}
    )

    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_API_KEY] == NEW_KEY


async def test_reconfigure_with_an_empty_key_keeps_the_old_one(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)
    mock_tautulli(aioclient_mock, OTHER_URL, KEY)
    entry = make_entry(hass)
    await setup(hass, entry)

    result = await start_reconfigure(hass, entry)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: OTHER_URL}
    )

    assert result["reason"] == "reconfigure_successful"
    assert entry.data == {CONF_URL: OTHER_URL, CONF_API_KEY: KEY, CONF_LANGUAGE: "en"}


async def test_reconfigure_with_a_wrong_key_shows_an_error(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)
    aioclient_mock.get(
        f"{OTHER_URL}/api/v2",
        params={"apikey": "wrong", "cmd": "get_tautulli_info"},
        json={"response": {"result": "error", "message": "Invalid apikey"}},
    )
    entry = make_entry(hass)
    await setup(hass, entry)

    result = await start_reconfigure(hass, entry)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: OTHER_URL, CONF_API_KEY: "wrong"}
    )

    assert result["type"] is FlowResultType.FORM
    assert result["errors"] == {"base": "cannot_connect"}
    assert entry.data == {CONF_URL: URL, CONF_API_KEY: KEY}


async def test_reconfigure_to_a_url_that_is_already_set_up(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)
    mock_tautulli(aioclient_mock, OTHER_URL, KEY)
    entry = make_entry(hass)
    other = make_entry(hass, OTHER_URL)
    await setup(hass, entry)
    assert other.state is ConfigEntryState.LOADED

    result = await start_reconfigure(hass, entry)
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: OTHER_URL}
    )

    assert result["type"] is FlowResultType.ABORT
    assert result["reason"] == "already_configured"
    assert entry.data[CONF_URL] == URL


async def test_reconfigure_keeps_the_entity_ids(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)
    mock_tautulli(aioclient_mock, OTHER_URL, NEW_KEY)
    entry = make_entry(hass)
    await setup(hass, entry)
    before = entity_ids(hass, entry)
    assert before

    result = await start_reconfigure(hass, entry)
    await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: OTHER_URL, CONF_API_KEY: NEW_KEY}
    )
    await hass.async_block_till_done()

    assert entity_ids(hass, entry) == before
    movies = before[f"{entry.entry_id}_total_movies"]
    assert hass.states.get(movies).state == "10"


# --- first setup still works ---


async def test_user_flow_creates_an_entry(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    result = await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: URL + "/", CONF_API_KEY: KEY}
    )

    assert result["type"] is FlowResultType.CREATE_ENTRY
    assert result["data"] == {CONF_URL: URL, CONF_API_KEY: KEY, CONF_LANGUAGE: "en"}


# --- names, language and maker ---


def friendly_names(hass, entry):
    return {
        unique_id: hass.states.get(entity_id).attributes["friendly_name"]
        for unique_id, entity_id in entity_ids(hass, entry).items()
        if hass.states.get(entity_id)
    }


async def test_an_entry_without_a_language_keeps_the_english_names(
    hass, aioclient_mock
):
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)  # made before the language choice existed
    await setup(hass, entry)

    names = friendly_names(hass, entry)
    assert names[f"{entry.entry_id}_total_movies"] == "Tautulli Extended Total Movies"
    assert names[f"{entry.entry_id}_streams_7d"] == "Tautulli Extended Streams (7 Days)"


async def test_danish_names(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={CONF_URL: URL, CONF_API_KEY: KEY, CONF_LANGUAGE: "da"},
        unique_id=URL,
    )
    entry.add_to_hass(hass)
    await setup(hass, entry)

    names = friendly_names(hass, entry)
    assert names[f"{entry.entry_id}_total_movies"] == "Tautulli Extended Film i alt"
    assert (
        names[f"{entry.entry_id}_streams_30d"]
        == "Tautulli Extended Afspilninger (30 dage)"
    )


async def test_reconfigure_changes_the_language_but_not_the_entity_ids(
    hass, aioclient_mock
):
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)
    await setup(hass, entry)
    ids = entity_ids(hass, entry)

    result = await start_reconfigure(hass, entry)
    await hass.config_entries.flow.async_configure(
        result["flow_id"], {CONF_URL: URL, CONF_LANGUAGE: "da"}
    )
    await hass.async_block_till_done()

    assert entry.data[CONF_LANGUAGE] == "da"
    assert entity_ids(hass, entry) == ids
    assert friendly_names(hass, entry)[f"{entry.entry_id}_total_movies"] == (
        "Tautulli Extended Film i alt"
    )


async def test_new_setup_preselects_the_language_of_home_assistant(
    hass, aioclient_mock
):
    hass.config.language = "da"
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    default = next(
        key.default() for key in result["data_schema"].schema if key == CONF_LANGUAGE
    )
    assert default == "da"

    hass.config.language = "de"  # not supported: English
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": "user"}
    )
    default = next(
        key.default() for key in result["data_schema"].schema if key == CONF_LANGUAGE
    )
    assert default == "en"


async def test_the_device_is_made_by_mac_o_kay(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)
    await setup(hass, entry)

    devices = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
    assert [d.manufacturer for d in devices] == ["Mac O Kay"]


# --- errors ---


async def test_an_http_error_does_not_put_the_api_key_in_the_log(
    hass, aioclient_mock, caplog
):
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)
    await setup(hass, entry)
    coordinator = _coordinator(hass, entry)

    url = YarlURL(f"{URL}/api/v2?apikey={KEY}&cmd=get_activity")
    error = ClientResponseError(
        RequestInfo(url, "GET", CIMultiDictProxy(CIMultiDict()), url),
        (),
        status=500,
        message="Internal Server Error",
    )
    aioclient_mock.clear_requests()
    for cmd in ("get_libraries", "get_activity"):
        aioclient_mock.get(
            f"{URL}/api/v2", params={"apikey": KEY, "cmd": cmd}, exc=error
        )
    await coordinator.async_refresh()

    assert not coordinator.last_update_success
    assert "HTTP 500" in caplog.text
    assert KEY not in caplog.text


async def test_setup_is_retried_when_tautulli_is_down(hass, aioclient_mock):
    for cmd in ("get_libraries", "get_activity"):
        aioclient_mock.get(
            f"{URL}/api/v2", params={"apikey": KEY, "cmd": cmd}, exc=TimeoutError
        )
    aioclient_mock.get(
        f"{URL}/api/v2",
        params={"apikey": KEY, "cmd": "get_plays_by_date", "time_range": "365"},
        exc=TimeoutError,
    )
    entry = make_entry(hass)
    await setup(hass, entry)

    assert entry.state is ConfigEntryState.SETUP_RETRY


# --- the date changes ---


async def test_play_history_is_fetched_as_soon_as_the_date_changes(
    hass, aioclient_mock, freezer
):
    await hass.config.async_set_time_zone("Europe/Copenhagen")
    freezer.move_to("2026-12-10 23:58:00+01:00")
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)
    await setup(hass, entry)
    coordinator = _coordinator(hass, entry)

    freezer.move_to("2026-12-10 23:59:00+01:00")
    await coordinator.async_refresh()
    assert plays_calls(aioclient_mock) == 1

    freezer.move_to("2026-12-11 00:00:10+01:00")
    await coordinator.async_refresh()
    assert plays_calls(aioclient_mock) == 2

    freezer.move_to("2026-12-11 00:01:10+01:00")
    await coordinator.async_refresh()
    assert plays_calls(aioclient_mock) == 2


# --- recently added ---


async def enable_latest(hass, entry):
    """Enable the two sensors that are off by default and return their ids."""
    registry = er.async_get(hass)
    ids = entity_ids(hass, entry)
    movie = ids[f"{entry.entry_id}_latest_movie"]
    series = ids[f"{entry.entry_id}_latest_series"]
    for entity_id in (movie, series):
        assert registry.async_get(entity_id).disabled
        registry.async_update_entity(entity_id, disabled_by=None)
    await hass.config_entries.async_reload(entry.entry_id)
    await hass.async_block_till_done()
    return movie, series


async def test_latest_movie_and_series(hass, aioclient_mock):
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)
    await setup(hass, entry)
    movie, series = await enable_latest(hass, entry)

    state = hass.states.get(movie)
    assert state.state == "Arrival"
    assert state.attributes["year"] == 2016
    assert state.attributes["added_at"] == "2026-12-04T10:30:00+00:00"
    assert "show" not in state.attributes

    state = hass.states.get(series)
    assert state.state == "Severance - Season 2"
    assert state.attributes["show"] == "Severance"
    assert state.attributes["season"] == 2
    assert state.attributes["year"] is None


def test_an_episode_is_named_by_show_and_number():
    assert _describe(EPISODE)["state"] == "Severance - S02E01"
    assert _describe(EPISODE | {"media_index": ""})["state"] == (
        "Severance - Hello, Ms. Cobel"
    )


async def test_plex_offline_keeps_the_other_sensors(hass, aioclient_mock, freezer):
    mock_tautulli(aioclient_mock)
    entry = make_entry(hass)
    await setup(hass, entry)
    coordinator = _coordinator(hass, entry)

    aioclient_mock.clear_requests()
    aioclient_mock.get(
        f"{URL}/api/v2",
        params=recently_added(KEY, "movie"),
        json=ok({"recently_added": []}),
    )
    aioclient_mock.get(
        f"{URL}/api/v2", params=recently_added(KEY, "show"), exc=TimeoutError
    )
    mock_tautulli(aioclient_mock)
    freezer.tick(timedelta(minutes=15))
    await coordinator.async_refresh()

    assert coordinator.last_update_success
    assert coordinator.data["latest_movie"]["state"] == "Arrival"
    assert coordinator.data["latest_series"]["state"] == "Severance - Season 2"
