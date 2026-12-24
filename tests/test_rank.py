import typing
import xml.etree.ElementTree as ET

import babelfish
import pytest

from plexy import WatchingPreference
from plexy.api import AudioCodec, Stream, SubtitleCodec, VideoPart
from tests.builders import audio, media_part, part, preferences, subtitle, video, video_stream

DUBBED = WatchingPreference.DUBBED
ORIGINAL = WatchingPreference.ORIGINAL


def video_part(*streams: ET.Element) -> VideoPart:
    return VideoPart("Movie 1", media_part(video(part(*streams))))


@pytest.mark.parametrize(
    ("language", "streams", "expected"),
    [
        pytest.param("pt-BR", [subtitle("pt", 1), subtitle("pt-BR", 2)], 2, id="exact language"),
        pytest.param("pt-BR", [subtitle("en", 1), subtitle("pt", 2)], 2, id="same base language"),
        pytest.param("fr", [subtitle("fr", 2), subtitle("fr", 1)], 1, id="lower index"),
        pytest.param("no", [subtitle("de", 1), subtitle("nb", 2)], 2, id="Norwegian Bokmal for Norwegian"),
        pytest.param("nb", [subtitle("de", 1), subtitle("no", 2)], 2, id="Norwegian for Norwegian Bokmal"),
        pytest.param(
            "nb", [subtitle(None, 1), subtitle("no", 2, forced="1")], 2, id="Norwegian before unknown language"
        ),
        pytest.param("nb", [subtitle("nn", 1), subtitle("no", 2), subtitle("nb", 3)], 3, id="exact Norwegian first"),
        pytest.param("fr", [subtitle(None, 1), subtitle("fr", 2)], 2, id="same language before unknown language"),
        pytest.param("fr", [subtitle("de", 1), subtitle(None, 2)], 2, id="unknown language, not another language"),
        pytest.param("zh-TW-Hant", [subtitle("zh-CN", 1), subtitle("zh-TW", 2)], 2, id="same country"),
        pytest.param("zh-TW-Hant", [subtitle("zh-TW", 2), subtitle("zh-CN", 1)], 2, id="same country, reverse order"),
        pytest.param("zh-TW-Hant", [subtitle("zh-HK", 2), subtitle("zh-CN", 1)], 1, id="other country, lower index"),
        pytest.param(
            "en",
            [subtitle("en", 1, title="SDH", extendedDisplayTitle="English SDH (SRT)"), subtitle("en", 2)],
            2,
            id="normal before SDH",
        ),
        pytest.param(
            "en",
            [subtitle("en", 1, title="CC", extendedDisplayTitle="English CC (SRT)"), subtitle("en", 2)],
            2,
            id="normal before closed caption",
        ),
        pytest.param(
            "en", [subtitle("en", 1, codec="eia_608"), subtitle("en", 2)], 2, id="normal before closed caption codec"
        ),
        pytest.param(
            "en",
            [subtitle("en-US", 3), subtitle("en", 4, title="SDH", extendedDisplayTitle="English SDH (SRT)")],
            3,
            id="matching normal before matching SDH",
        ),
        pytest.param(
            "pt-BR",
            [subtitle("pt", 3), subtitle("pt-BR", 4, title="SDH", extendedDisplayTitle="Portuguese SDH (SRT)")],
            4,
            id="matching SDH before other country",
        ),
        pytest.param(
            "zh-Hant",
            [subtitle("zh-Hans", 3), subtitle("zh-Hant", 4, title="SDH", extendedDisplayTitle="Chinese SDH (SRT)")],
            4,
            id="matching SDH before other script",
        ),
        pytest.param("en", [subtitle("en-US", 3), subtitle("en", 4)], 4, id="exact language between normal streams"),
        pytest.param(
            "en",
            [
                subtitle("en-US", 3, title="SDH", extendedDisplayTitle="English SDH (SRT)"),
                subtitle("en", 4, title="SDH", extendedDisplayTitle="English SDH (SRT)"),
            ],
            4,
            id="exact language between SDH streams",
        ),
        pytest.param(
            "en-US",
            [subtitle("en", 3), subtitle("en-US", 4, title="SDH", extendedDisplayTitle="English SDH (SRT)")],
            4,
            id="matching SDH before normal with no country",
        ),
        pytest.param("pt-BR", [subtitle("pt-BR", 6), subtitle("pt-BR", -1, id="47")], 6, id="embedded before external"),
        pytest.param(
            "en",
            [
                subtitle(
                    "en", 3, title="Signs & Songs", extendedDisplayTitle="Signs & Songs - English (SRT)", forced="1"
                ),
                subtitle("en", 4, title="Full Subtitles", extendedDisplayTitle="Full Subtitles - English (SRT)"),
            ],
            4,
            id="full before forced",
        ),
        pytest.param(
            "en",
            [
                subtitle("en", 3, title="English [Forced]", extendedDisplayTitle="English [Forced] (SRT)", forced="1"),
                subtitle("en", 4),
            ],
            4,
            id="full before forced title",
        ),
        pytest.param(
            "en",
            [
                subtitle("en", 3, title="Signs & Songs", extendedDisplayTitle="Signs & Songs - English (SRT)"),
                subtitle("en", 4, title="Full Subtitles", extendedDisplayTitle="Full Subtitles - English (SRT)"),
            ],
            4,
            id="full before signs and songs title",
        ),
        pytest.param(
            "en", [subtitle("en", 3, hearingImpaired="1"), subtitle("en", 4)], 4, id="normal before Plex SDH flag"
        ),
        pytest.param(
            "en-US",
            [subtitle("en-US", 3, forced="1"), subtitle("en-GB", 4)],
            4,
            id="full other country before matching forced",
        ),
        pytest.param(
            "zh-Hant",
            [subtitle("zh-Hant", 3, forced="1"), subtitle("zh-Hans", 4)],
            4,
            id="full other script before matching forced",
        ),
        pytest.param(
            "en",
            [subtitle("en", 3, forced="1"), subtitle("en", 4, title="SDH", extendedDisplayTitle="English SDH (SRT)")],
            4,
            id="SDH before forced",
        ),
        pytest.param(
            "en", [subtitle("de", 3), subtitle("en", 4, forced="1")], 4, id="forced before other base language"
        ),
    ],
)
def test_subtitle_rank(language: str, streams: list[ET.Element], expected: int) -> None:
    # given
    target = video_part(audio("ja", 0, selected=True), *streams)

    # when
    chosen = target.choose_subtitle_track(preferences(DUBBED, language))

    # then
    assert chosen is not None
    assert chosen.index == expected


def test_no_subtitle_codec_left_keeps_the_selection() -> None:
    # given
    target = video_part(audio("ja", 0, selected=True), subtitle("de", 1, selected=True), subtitle("en", 2))

    # when
    chosen = target.choose_subtitle_track(preferences(DUBBED, "en", subtitle_codecs={SubtitleCodec.PGS}))

    # then
    assert chosen is not None
    assert chosen.index == 1


@pytest.mark.parametrize(
    ("watching_preference", "streams", "expected"),
    [
        pytest.param(DUBBED, [audio("ja", 1, selected=True), audio("en", 2)], 2, id="dubbed"),
        pytest.param(
            DUBBED,
            [audio("ja", 1, selected=True), audio("en-US", 2), audio("en", 3)],
            3,
            id="exact language between normal streams",
        ),
        pytest.param(
            DUBBED,
            [audio("en", 1, title="Commentary", extendedDisplayTitle="English Commentary (AAC)"), audio("en", 2)],
            2,
            id="normal before commentary",
        ),
        pytest.param(
            DUBBED,
            [
                audio("en", 1, title="Audio Description", extendedDisplayTitle="English Audio Description (AAC)"),
                audio("en", 2),
            ],
            2,
            id="normal before audio description",
        ),
        pytest.param(
            DUBBED,
            [audio("en", 1, visualImpaired="1"), audio("en", 2)],
            2,
            id="normal before Plex audio description flag",
        ),
        pytest.param(
            ORIGINAL,
            [video_stream("ja"), audio("en", 1, selected=True), audio("ja", 2)],
            2,
            id="original language from the video stream",
        ),
        pytest.param(
            ORIGINAL,
            [video_stream(None), audio("en", 1, selected=True), audio("ja", 2, default=True)],
            2,
            id="original language from the default audio stream",
        ),
        pytest.param(
            DUBBED,
            [video_stream("ja"), audio("fr", 1, selected=True), audio("ja", 2)],
            2,
            id="dubbed with no track in the language uses the original audio",
        ),
        pytest.param(
            DUBBED,
            [video_stream("ja"), audio("ja", 1, selected=True), audio("en", 2, title="Commentary")],
            1,
            id="dubbed: full original before commentary in the language",
        ),
        pytest.param(
            DUBBED,
            [video_stream("ja"), audio("ja", 1, selected=True), audio("en", 2, title="Audio Description")],
            1,
            id="dubbed: full original before audio description in the language",
        ),
        pytest.param(
            DUBBED,
            [video_stream("ja"), audio("ja", 1, title="Commentary"), audio("en", 2, title="Commentary")],
            2,
            id="dubbed: commentary in the language when there is no full track",
        ),
        pytest.param(
            ORIGINAL,
            [video_stream("ja"), audio("ja", 1, title="Commentary"), audio("fr", 2)],
            2,
            id="original: full other language before original commentary",
        ),
        pytest.param(
            DUBBED,
            [video_stream("ja"), audio("ja", 1), audio("en", 2, title="Foreign Language Dub")],
            2,
            id="dubbed: a forced word in an audio title has no effect",
        ),
        pytest.param(
            ORIGINAL,
            [video_stream("ja"), audio("fr", 1), audio("en", 2, selected=True)],
            2,
            id="original with no track in the original language keeps the selection",
        ),
        pytest.param(
            ORIGINAL,
            [video_stream("ja"), audio("fr", 2), audio("en", 1)],
            1,
            id="original with no track in the original language and no selection",
        ),
        pytest.param(
            ORIGINAL,
            [video_stream(None), audio(None, 1), audio(None, 2, selected=True), audio("en", 3, title="Commentary")],
            2,
            id="original language only from a commentary keeps the selection",
        ),
        pytest.param(
            DUBBED,
            [video_stream("ja"), audio("ja", 1, title="Commentary"), audio("fr", 2, selected=True)],
            2,
            id="dubbed does not fall back to an original commentary",
        ),
        pytest.param(
            DUBBED,
            [video_stream("ja"), audio("ja", 1, title="Audio Description"), audio("fr", 2)],
            2,
            id="dubbed does not fall back to an original audio description",
        ),
        pytest.param(
            DUBBED,
            [video_stream("ja"), audio("ja", 1, title="Commentary"), audio("ja", 2, title="Commentary")],
            1,
            id="dubbed falls back to a commentary when there is no full track",
        ),
        pytest.param(
            DUBBED,
            [video_stream(None), audio("fr", 1, title="Commentary"), audio(None, 2, selected=True)],
            2,
            id="dubbed does not fall back to a commentary when the main track has no language",
        ),
        pytest.param(
            ORIGINAL,
            [video_stream(None), audio(None, 1), audio(None, 2, selected=True)],
            2,
            id="unknown original language keeps the selection",
        ),
        pytest.param(
            ORIGINAL,
            [video_stream(None), audio(None, 2), audio(None, 1)],
            1,
            id="unknown original language and no selection",
        ),
        pytest.param(
            DUBBED,
            [video_stream(None), audio(None, 1), audio(None, 2, selected=True)],
            2,
            id="dubbed with unknown languages keeps the selection",
        ),
    ],
)
def test_audio_rank(watching_preference: WatchingPreference, streams: list[ET.Element], expected: int) -> None:
    # given
    target = video_part(*streams)

    # when
    chosen = target.choose_audio_track(preferences(watching_preference, "en"))

    # then
    assert chosen is not None
    assert chosen.index == expected


@pytest.mark.parametrize(
    ("language", "streams", "expected"),
    [
        pytest.param(
            "ja",
            [video_stream("en"), audio("en", 1, selected=True, default=True), audio("ja", 2)],
            2,
            id="given language with a track wins over the default track",
        ),
        pytest.param(
            "no",
            [video_stream("en"), audio("en", 1, selected=True, default=True), audio("nb", 2)],
            2,
            id="given Norwegian with a Norwegian Bokmal track",
        ),
        pytest.param(
            "no",
            [video_stream("nb"), audio("no", 1, selected=True), audio("nb", 2)],
            2,
            id="Norwegian Bokmal of the video stream when Norwegian is given",
        ),
        pytest.param(
            "de",
            [video_stream("en"), audio("en", 1, selected=True, default=True), audio("ja", 2)],
            1,
            id="given language with no track uses the media",
        ),
        pytest.param(
            "ja",
            [video_stream("en"), audio("fr", 1), audio("en", 2, selected=True), audio("ja", 3, title="Commentary")],
            2,
            id="given language with only a commentary keeps the selection",
        ),
        pytest.param(
            "en",
            [video_stream("en-US"), audio("en-US", 1, default=True), audio("en", 2, selected=True)],
            1,
            id="country of the video stream when the base language is the same",
        ),
        pytest.param(
            "en",
            [video_stream(None), audio("en-US", 1, default=True), audio("en", 2, selected=True)],
            1,
            id="country of the default audio stream when the base language is the same",
        ),
        pytest.param(
            "fr",
            [video_stream("en"), audio("fr-CA", 1, default=True), audio("fr", 2), audio("en", 3, selected=True)],
            2,
            id="given language when the video stream has another language",
        ),
    ],
)
def test_given_original_language(language: str, streams: list[ET.Element], expected: int) -> None:
    # given
    target = VideoPart("Movie 1", media_part(video(part(*streams))), babelfish.Language.fromietf(language))

    # when
    chosen = target.choose_audio_track(preferences(ORIGINAL, "en"))

    # then
    assert chosen is not None
    assert chosen.index == expected


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        pytest.param({}, 2, id="no codec option"),
        pytest.param({"audio_codecs": {AudioCodec.AAC}}, 3, id="accepted codec"),
        pytest.param({"excluded_audio_codecs": {AudioCodec.DTS}}, 3, id="excluded codec"),
        pytest.param({"audio_codecs": {AudioCodec.FLAC}}, 1, id="no codec left keeps the selection"),
        pytest.param({"keep_selected_audio": True}, 1, id="keep selected"),
    ],
)
def test_audio_options(options: dict[str, typing.Any], expected: int) -> None:
    # given
    target = video_part(audio("ja", 1, selected=True), audio("en", 2, codec="dca"), audio("en", 3))

    # when
    chosen = target.choose_audio_track(preferences(DUBBED, "en", **options))

    # then
    assert chosen is not None
    assert chosen.index == expected


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        pytest.param({}, 2, id="no codec option"),
        pytest.param({"subtitle_codecs": {SubtitleCodec.SRT}}, 3, id="accepted codec"),
        pytest.param({"excluded_subtitle_codecs": {SubtitleCodec.PGS}}, 3, id="excluded codec"),
    ],
)
def test_subtitle_options(options: dict[str, typing.Any], expected: int) -> None:
    # given
    target = video_part(audio("ja", 0, selected=True), subtitle("en", 2, codec="pgs"), subtitle("en", 3))

    # when
    chosen = target.choose_subtitle_track(preferences(DUBBED, "en", **options))

    # then
    assert chosen is not None
    assert chosen.index == expected


def test_unknown_original_language_does_not_keep_an_excluded_codec() -> None:
    # given
    target = video_part(audio(None, 1, codec="truehd", selected=True), audio(None, 2))
    prefs = preferences(ORIGINAL, "en", excluded_audio_codecs={AudioCodec.DOLBY_DIGITAL_TRUEHD})

    # when
    chosen = target.choose_audio_track(prefs)

    # then
    assert chosen is not None
    assert chosen.index == 2


@pytest.mark.parametrize(("language", "track"), [("pt-BR", "pt"), ("no", "nb"), ("nn", "no")])
def test_dubbed_accepts_the_same_base_language(language: str, track: str) -> None:
    # given
    target = video_part(video_stream("ja"), audio("ja", 1, selected=True), audio(track, 2))

    # when
    chosen = target.choose_audio_track(preferences(DUBBED, language))

    # then
    assert chosen is not None
    assert chosen.index == 2


def test_excluded_full_track_allows_a_commentary() -> None:
    # given
    target = video_part(
        video_stream("en"), audio("en", 1, title="Commentary"), audio("en", 2, codec="truehd", selected=True)
    )
    prefs = preferences(DUBBED, "en", excluded_audio_codecs={AudioCodec.DOLBY_DIGITAL_TRUEHD})

    # when
    chosen = target.choose_audio_track(prefs)

    # then
    assert chosen is not None
    assert chosen.index == 1


def test_dubbed_excluded_codec_uses_the_original_audio() -> None:
    # given
    target = video_part(video_stream("ja"), audio("fr", 1), audio("ja", 2), audio("en", 3, codec="truehd"))
    prefs = preferences(DUBBED, "en", excluded_audio_codecs={AudioCodec.DOLBY_DIGITAL_TRUEHD})

    # when
    chosen = target.choose_audio_track(prefs)

    # then
    assert chosen is not None
    assert chosen.index == 2


def test_channel_names_are_not_a_country() -> None:
    # given
    channels = "EAC3 8 Channels (FL+FR+FC+LFE+SL+SR+TFL+TFR)"
    titles = {
        "displayTitle": f"English ({channels} + Atmos)",
        "extendedDisplayTitle": f"Atmos 7.1 (English {channels})",
    }
    target = video_part(video_stream("en"), audio("en", 1, codec="eac3", **titles), audio("en", 2, selected=True))

    # when
    chosen = target.choose_audio_track(preferences(ORIGINAL, "pt-BR"))

    # then
    assert chosen is not None
    assert (str(chosen.language), chosen.index) == ("en", 1)


def test_flag_word_in_short_title() -> None:
    # given
    elem = video(part(subtitle("pt", 1, title="SDH", displayTitle="Portuguese", extendedDisplayTitle=None)))

    # when
    stream = Stream.from_stream(media_part(elem).subtitleStreams()[0])

    # then
    assert stream.hearing_impaired
