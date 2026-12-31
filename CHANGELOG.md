# Changelog

## Unreleased

- plexy now works with babelfish 0.7. It continues to work with babelfish 0.6.
- plexy now requires trakit 0.7.2.

## 0.5.1

- plexy is faster. In one test with 100 videos, the time for each video changed from 34 ms to 16 ms. plexy now gets the streams of up to 50 videos in one request. It also reads each different stream title only one time.
- plexy now skips a video that Plex removes during the run, and shows a warning. Before, plexy stopped with a traceback.
- When two `--title` filters find the same video, plexy now counts it one time.
- plexy now requires trakit 0.7.1. It reads long stream titles faster.

## 0.5.0

- New configuration keys `audio` and `subtitles`, for users who know more than one language. `audio` is an order of languages, for example the German dub, or else the original audio. `subtitles` gives the subtitles for each audio language. `--language`, `original`, and `dubbed` continue to work. See "More than one language" in the README.
- `dubbed` now uses TMDB to find the original audio when there is no dub. Before, only `original` used it. This needs a TMDB key.
- A YAML file that is not valid now gives a clear error with the line number. Before, plexy stopped with a traceback.
- For Python scripts: `Preferences` now has `audio` and `subtitles` in place of `watching_preference`, `language`, and `force_subtitles`.

## 0.4.0

- plexy no longer selects a subtitle in another language. When no subtitle is in your language, plexy removes the subtitle selection. plexy can still select a subtitle with an unknown language. To keep the subtitle that you selected, use `--keep-selected-subtitle`.
- `dubbed` now selects the original audio when no audio track is in your language.
- plexy now selects a commentary or audio description track only when there is no full audio track. Before, a commentary in your language came before the full original audio.
- plexy now keeps the selected audio when no audio track is in the language that it looks for. Before, it selected the first track. If no audio is selected, or if plexy cannot use the selected track, plexy selects the best track by its rules.
- Fix `--title` with season 0 or episode 0. `The Boys s00` now selects only the specials, not all the episodes.
- Fix `--title` with a year for a show, a season, or an episode. The year is now the year of the show, not of the episode.
- Fix a crash in `original` when plexy cannot find the original language.
- `--language` is now required. Before, plexy stopped with a traceback when it was missing. In some cases, plexy changed the audio first.
- A key with no value in a configuration file now has no effect. An empty YAML file also has no effect.
- `language: no` in a YAML file now gives a clear error. YAML reads `no` as false. Write `language: "no"`.
- Fix a crash when a title in a configuration file is a number, for example `1917`.
- plexy now treats the Norwegian codes `no`, `nb`, and `nn` as the same language. The exact code still comes first.
- Fix the language of an audio track when Plex shows its channel names, for example `8 Channels (FL+FR+FC+LFE+SL+SR)`. plexy read `SL` as Sierra Leone, and then selected another track.
- plexy now requires trakit 0.7.0. When Plex gives no language, plexy no longer reads "Serbian (Latin)" as Latin American Spanish.

## 0.3.1

- plexy now requires trakit 0.6.0. trakit now finds more forced streams: "Signs", "Foreign", and "S&S" in the stream title. It reads "LA" after Spanish as Latin America (`es-419`).

## 0.3.0

- Add support for Python 3.15.
- New tagline: "Your language, your way". `plexy --help` and the PyPI summary show it.
- New README for new users, with the common scenarios and a demo GIF. The full CLI reference is in `docs/usage.md`.
- Fix the stream rank when the desired language has no country or script. With `--language en`, plexy now selects a normal `en-US` subtitle before an `en` SDH subtitle. With `en-US` audio, plexy no longer selects subtitles. See "Rank of the streams" in `docs/stream-selection.md`.
- Fix the stream rank for forced and audio description streams. plexy now selects a full subtitle before a forced "Signs & Songs" subtitle in the same base language. plexy reads the `forced`, `hearingImpaired`, and `visualImpaired` flags from Plex, and the flag words in all the title fields. plexy now requires trakit 0.5.0.
- Add `--user` and the `user` configuration key. With the token of the server admin, plexy sets the preferences for this Plex user.
- Read the Plex token and the TMDB key from the env vars `PLEXY_TOKEN` and `PLEXY_TMDB_KEY`, or from a file with `PLEXY_TOKEN_FILE` and `PLEXY_TMDB_KEY_FILE`. Docker secrets use the `_FILE` method. See "Token and TMDB key" in `docs/usage.md`.
- Fix a `TypeError` in `preferences` with `--debug`.

## 0.2.2

- Fix `original` with a TMDB key when the media language has a country. TMDB gives `en` and the video is `en-US`: plexy now selects the `en-US` audio stream, not the `en` stream.

## 0.2.1

- The Docker image now reads YAML configuration files.
- Add the `--tmdb-key` option. With a TMDB key, `original` gets the original language from TMDB, not from the media file. plexy keeps the TMDB answers in a cache.
- Fix the stream rank when two streams have the same language but different countries. plexy now selects the stream with the desired country.
