# Stream selection

plexy selects one audio stream and one subtitle stream (or no subtitle) for each media part. It writes the
selection to the Plex server. The code is in `plexy/api.py` (`VideoPart`).

## Languages

`Preferences` has two values that select the languages:

- `audio`: what the user wants to hear, in order. A list of languages and `original`.
- `subtitles`: what the user wants to read, in order, for each audio language. The key `None` (`"*"` in the
  config file) is all other audio. An empty list (`none` in the config file) is no subtitles.

The config file gives them directly. `--language` and the watching preference are a short form
(`expand_watching_preference`):

| Short form | `audio` | `subtitles` |
| --- | --- | --- |
| `--language X original` | `[original]` | `X: none`, `"*": [X]` |
| `--language X dubbed` | `[X, original]` | `X: none`, `"*": [X]` |
| With `--force-subtitles` | no change | `"*": [X]` |

### Original language

For `original`, plexy finds the original language in this order:

1. TMDB, when the user gives a TMDB key and an audio stream has the TMDB language (see below).
2. The language of the default video stream.
3. The language of the default audio stream.

TMDB gives only the base language, with no country. When the language of step 2 or 3 has the same base
language, plexy uses it. For example, TMDB gives `en` and the video stream is `en-US`: the target is `en-US`.

## Original language from TMDB

`plexy/original_language.py` has `OriginalLanguages`. It finds the `tmdb://` guid of the movie, or of the
show of an episode. Then it gets `original_language` from the TMDB API.

- The key of each answer is the Plex guid of the movie or show. The answers go to
  `original_languages.jsonl` in the user cache directory (`appdirs`). A later run sends no request for them.
- One request for each movie and each show. Episodes of one show use one answer.
- A read access token goes in the `Authorization` header. A v3 API key goes in the URL, so plexy never logs
  the URL or the text of a request error.
- On `429`, the session waits (`Retry-After`) and sends the request again, at most 5 times.
- A `404` skips that title. Other errors stop TMDB for the rest of the run. Errors do not go to the cache.
- TMDB codes that are not ISO 639-1 (`xx`, `cn`) give no language. Then plexy uses the media streams.

## Audio and subtitle

1. Remove the streams that the codec options exclude. If the user gives codecs, keep only those codecs.
   If no stream is left, keep the current selection.
2. For audio, remove the commentary and audio description streams when there is another stream in any language.
3. For audio, read the `audio` list in order. Use the first entry that has a stream with the same base language,
   and select the best stream by rank (see below). If no entry has a stream, keep the current selection if it is
   available. Otherwise, select the first stream by rank. The target is then the original language if `original`
   is in the list, or else an unknown language.
4. For subtitles, find the languages for the selected audio. Use the key of `subtitles` that the audio language
   matches (see "Rank of the streams"). If two keys match, the more specific key wins. If no key matches, use
   `"*"`. If the list is empty, remove the subtitle selection.
5. For subtitles, select the first of these streams. In one language, the rank decides:
   1. A full stream, in the order of the languages.
   2. A stream with missing content, in the order of the languages.
   3. A stream with an unknown language.

For example, with `[pt-BR, en]`, a full `en` stream comes before a forced `pt-BR` stream. A `pt-PT` stream comes
before an `en` stream, because it has the same base language as `pt-BR`.

plexy does not select a subtitle stream in a base language that is not in the list. If the codec options leave
only such streams, plexy removes the subtitle selection. If they leave no stream, plexy keeps it (step 1).

The "keep selected" options keep the current audio or subtitle selection. If no subtitle is selected,
`--keep-selected-subtitle` has no effect.

## Rank of the streams

plexy sorts the streams by rank and selects the first. The code is `VideoPart.__get_lang_key`.

### Terms

- **Target**: the language that plexy looks for. It is an entry of the `audio` list or of the subtitle
  languages. For `original`, it is the original language.
- **Parts of a language**: a base language (`alpha3`), and an optional script, country, and region. `en` has only
  a base language. `pt-BR` has a country. `zh-Hant` has a script. `zh-TW-Hant` has both. `es-419` (Latin American
  Spanish) has a region. The Norwegian codes `no`, `nb`, and `nn` are the same base language.
- **Match**: a stream matches the target when each part that the target has is the same in the stream. A part
  that the target does not have has no effect. The target `en` matches `en`, `en-US`, and `en-GB`. The target
  `pt-BR` matches only `pt-BR`. The target `es-419` does not match `es-MX`. The target `zh-TW-Hant`
  does not match `zh-TW`, because `zh-TW` has no script.
- **Flag**: a mark on a stream. plexy reads a flag from Plex (`forced`, `hearingImpaired`, `visualImpaired`)
  or from a word in the title fields (`trakit`). It reads all the title fields of the stream.
  It ignores the channel names that Plex adds, for example `8 Channels (FL+FR+FC+LFE+SL+SR)`.
- **Missing content**: a forced, commentary, or audio description stream. It does not have all the dialogue.
  A forced subtitle has only some lines, for example "Signs & Songs".
- **Extra content**: a closed-caption or hearing-impaired (SDH) stream. It has all the dialogue and more text.
- **Full stream**: a stream with no missing content. A normal stream has no flag.
- **External stream**: a subtitle file next to the media file. An embedded stream is in the media file.

### Groups

The groups, from best to worst:

1. Full streams with the same base language as the target, in this order:
   1. Normal streams that match the target.
   2. Streams with extra content that match the target.
   3. Streams that do not match the target, in this order:
      1. Same script as the target, other country.
      2. Other script, same country as the target.
      3. Other script and other country.

      A part that the target does not have counts as the same. For example, with the target `pt-BR`, `pt`
      and `pt-PT` both have the same script.
2. Streams with missing content and the same base language as the target, in the order of group 1.
3. Streams in another base language, or with an unknown language. For subtitles, only the streams with an
   unknown language.

For audio, plexy uses commentary and audio description streams only when there is no other stream (see "Audio
and subtitle", step 2).

### Order in a group

In each group, and in each step of a group, plexy uses these rules in this order:

1. A normal stream comes first. Then an SDH stream, a closed-caption stream, an audio description stream, a
   forced stream, and a commentary stream.
2. A stream in the exact target language comes first. With the target `fr`, `fr` comes before `fr-CA`.
   With the target `nb`, `nb` comes before `no` and `nn`.
3. An embedded stream comes before an external stream.
4. The stream with the lower index comes first.

### Examples

| Target | Streams | Selected | Why |
| --- | --- | --- | --- |
| `en` | `en-US` normal, `en` SDH | `en-US` normal | Both match. A normal stream comes before an SDH stream. |
| `en` | `en-US` normal, `en` normal | `en` normal | Both match and are normal. `en` is the exact target. |
| `pt-BR` | `pt-BR` SDH, `pt` normal | `pt-BR` SDH | Only `pt-BR` matches. A match comes first, also with extra content. |
| `zh-Hant` | `zh-Hant` SDH, `zh-Hans` normal | `zh-Hant` SDH | Only `zh-Hant` matches. A match comes first, also with extra content. |
| `en-US` | `en-US` SDH, `en-GB` normal | `en-US` SDH | Only `en-US` matches. A match comes first, also with extra content. |
| `zh-TW-Hant` | `zh-CN` normal, `zh-TW` normal | `zh-TW` normal | No stream matches. `zh-TW` has the same country as the target. |
| `pt-BR` | `pt-BR` external, `pt-BR` embedded | `pt-BR` embedded | Both match and are normal. An embedded stream comes first. |
| `en` | `en` "Signs & Songs", `en` "Full Subtitles" | `en` "Full Subtitles" | "Signs & Songs" is forced. A full stream comes first. |
| `en-US` | `en-US` forced, `en-GB` normal | `en-GB` normal | Only `en-US` matches, but it has missing content. A full stream comes first. |
| `zh-Hant` | `zh-Hant` forced, `zh-Hans` normal | `zh-Hans` normal | A full stream comes first, also in another script. |
| `en` (subtitle) | `en` forced, `de` normal | `en` forced | The only stream in the base language. Another base language comes last. |
| `en` (`dubbed` audio) | `en` commentary, `ja` normal | `ja` normal | A commentary is only for a media part with no other audio stream. |
| `en` (subtitle) | `de` normal, unknown normal | unknown normal | The unknown language can be `en`. |
| `en` (subtitle) | `de` normal | no subtitle | plexy does not select a subtitle in another base language. |

For audio, plexy first removes the commentary and audio description streams, if there is another stream. Then,
for audio and subtitles, the base language decides. Then a full stream comes before a stream with missing content. Then the
match with the target decides. Extra content decides only between streams in the same group.

Limit: with `en`, the country of the stream has no effect. Between `en-US` and `en-GB`, the lower index wins.
To get `en-US` first, type `en-US`. Then an `en-US` SDH stream comes before an `en-GB` normal stream.

### Audio language of the subtitles

The keys of `subtitles` use the same rule. The key `en` matches `en-US` audio. So with `--language en`, plexy
removes the subtitle selection for `en-US` audio, unless the user forces subtitles.

When you change this order, add a test for the new case in `tests/test_rank.py`.
