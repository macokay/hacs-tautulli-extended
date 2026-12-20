# Field report: Tautulli Extended in a real home

What it runs on, since when, and what we learned. Add to it whenever something worth telling happens. Only claims backed by data from the live install. No names, addresses, IP addresses or serial numbers.

## Getting the numbers in

The integration runs on one Home Assistant at home and reads one Tautulli, which watches one Plex server. On 20 December 2026 the sensors showed:

| Sensor | Value |
|---|---|
| Total Movies | 845 |
| Total TV Shows | 72 |
| Active Streams | 1 (a movie) |
| Streams (7 Days) | 18 |
| Streams (30 Days) | 96 |
| Streams (1 Year) | 1474 |

Home Assistant's own Tautulli integration runs next to it in the same Home Assistant. It reports who is watching and the bandwidth. This integration adds the library totals and the play counts over time.

## What the numbers said

- Tautulli names its series `Movies` and `TV`, whatever the libraries are called. Version 1.2.0 fixed the movie and series counts, which looked up the names of the libraries and never matched.
- Version 1.2.0 also fixed Streams (1 Year). The `Total` series was added to the others, so the number was doubled.
- The year of history changes slowly, so it is fetched every 15 minutes. Right after midnight the 7-day, 30-day and this-year totals can still describe the previous day for up to 15 minutes.

## Still open

- The 8 optional movie and series sensors are off by default and have not been turned on in this home.
