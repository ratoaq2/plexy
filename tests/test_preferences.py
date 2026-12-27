import typing

import pytest
from trakit import trakit

from plexy import Criteria, Plex, Preferences, Settings, Title, WatchingPreference, api
from plexy.api import VideoPart
from tests.builders import audio, part, preferences, video, video_stream
from tests.builders import subtitle as subtitle_stream
from tests.conftest import URL
from tests.fakeplex import FakePlex, Request

FakePlexFactory = typing.Callable[..., FakePlex]


def run(criteria: Criteria, prefs: Preferences) -> int:
    videos = Plex(Settings(url=URL, token="token")).search(criteria)
    return sum(len(video.save_preferences(prefs)) for video in videos)


def subtitle(part_id: int, stream_id: int) -> Request:
    return Request(f"/library/parts/{part_id}", {"allParts": "1", "subtitleStreamID": str(stream_id)})


@pytest.mark.parametrize(
    ("language", "force_subtitles", "expected"),
    [
        ("en", False, [subtitle(1, 0)]),
        ("en", True, [subtitle(1, 4)]),
        ("pt-BR", False, []),
        ("de", False, [subtitle(1, 3)]),
    ],
)
def test_movie_original(
    fake_plex: FakePlexFactory, language: str, force_subtitles: bool, expected: list[Request]
) -> None:
    # given
    fake = fake_plex("movie_1")
    prefs = preferences(WatchingPreference.ORIGINAL, language, force_subtitles=force_subtitles)

    # when
    changes = run(Criteria(), prefs)

    # then
    assert fake.puts == expected
    assert changes == len(expected)


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("en", [subtitle(1, 0)]),
        ("pt-BR", []),
        ("pt", [subtitle(1, 33)]),
    ],
)
def test_episode_original(fake_plex: FakePlexFactory, language: str, expected: list[Request]) -> None:
    # given
    fake = fake_plex("episode_1")

    # when
    run(Criteria(), preferences(WatchingPreference.ORIGINAL, language))

    # then
    assert fake.puts == expected


def test_second_run_changes_nothing(fake_plex: FakePlexFactory) -> None:
    # given
    fake = fake_plex("movie_1")
    prefs = preferences(WatchingPreference.ORIGINAL, "en")
    run(Criteria(), prefs)
    fake.puts.clear()

    # when
    changes = run(Criteria(), prefs)

    # then
    assert fake.puts == []
    assert changes == 0


def test_error_in_the_subtitle_choice_writes_nothing(
    fake_plex: FakePlexFactory, monkeypatch: pytest.MonkeyPatch
) -> None:
    # given
    fake = fake_plex(items=[video(part(video_stream("ja"), audio("en", 1, selected=True), audio("ja", 2)))])

    def fail(*args: typing.Any) -> None:
        raise RuntimeError

    monkeypatch.setattr(VideoPart, "choose_subtitle_track", fail)

    # when
    with pytest.raises(RuntimeError):
        run(Criteria(), preferences(WatchingPreference.ORIGINAL, "pt"))

    # then
    assert fake.puts == []


def test_keep_selected_subtitle_with_no_selection(fake_plex: FakePlexFactory) -> None:
    # given
    fake = fake_plex(items=[video(part(audio("en", 1, selected=True), subtitle_stream("pt", 2)))])

    # when
    run(Criteria(), preferences(WatchingPreference.ORIGINAL, "pt", keep_selected_subtitle=True))

    # then
    assert fake.puts == [subtitle(1, 3)]


def test_search_sends_show_filters(fake_plex: FakePlexFactory) -> None:
    # given
    fake = fake_plex("episode_1")

    # when
    run(Criteria(titles=[Title.from_string("Show 1 (2024) s00")]), preferences(WatchingPreference.ORIGINAL, "pt-BR"))

    # then
    params = [r.params for r in fake.searches if r.params["type"] == "4"][0]
    assert (params["show.title"], params["show.year"], params["season.index"]) == ("Show 1", "2024", "0")


def test_search_sends_title_filter(fake_plex: FakePlexFactory) -> None:
    # given
    fake = fake_plex("movie_1")

    # when
    run(
        Criteria(libraries=["Movies"], titles=[Title.from_string("Movie 1")]),
        preferences(WatchingPreference.ORIGINAL, "pt-BR"),
    )

    # then
    assert [(r.path, r.params["type"], r.params.get("title")) for r in fake.searches] == [
        ("/library/sections/1/all", "1", "Movie 1")
    ]


def test_two_searches_need_answers(fake_plex: FakePlexFactory) -> None:
    # given
    fake_plex("movie_1")
    criteria = Criteria(titles=[Title.from_string("Movie 1 (2017)"), Title.from_string("Movie 2 (2018)")])

    # when
    with pytest.raises(AssertionError, match="two times"):
        run(criteria, preferences(WatchingPreference.ORIGINAL, "en"))


def test_two_searches_with_answers(fake_plex: FakePlexFactory) -> None:
    # given
    fake = fake_plex("movie_1")
    fake.answer({"title": "Movie 1", "year": "2017"}, [1])
    criteria = Criteria(titles=[Title.from_string("Movie 1 (2017)"), Title.from_string("Movie 2 (2018)")])

    # when
    changes = run(criteria, preferences(WatchingPreference.ORIGINAL, "en"))

    # then
    assert [r.params.get("title") for r in fake.searches] == ["Movie 1", "Movie 2"]
    assert fake.puts == [subtitle(1, 0)]
    assert changes == 1


def test_many_videos_in_each_request(fake_plex: FakePlexFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    # given
    monkeypatch.setattr(api, "BATCH_SIZE", 2)
    streams = [audio("ja", 1, selected=True), subtitle_stream("en", 2)]
    fake = fake_plex(items=[video(part(*streams, part_id=n), rating_key=n) for n in (1, 2, 3)])
    plex = Plex(Settings(url=URL, token="token"))
    videos = plex.search(Criteria())

    # when
    for item in plex.with_streams(videos):
        item.save_preferences(preferences(WatchingPreference.ORIGINAL, "en"))

    # then
    paths = [r.path for r in fake.gets if r.path.startswith("/library/metadata/")]
    assert paths == ["/library/metadata/1,2", "/library/metadata/3"]
    assert fake.puts == [subtitle(1, 3), subtitle(2, 3), subtitle(3, 3)]


@pytest.mark.parametrize("batch_size", [1, 2])
def test_video_that_plex_no_longer_has(
    fake_plex: FakePlexFactory, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture, batch_size: int
) -> None:
    # given
    monkeypatch.setattr(api, "BATCH_SIZE", batch_size)
    fake = fake_plex(items=[video(rating_key=1), video(rating_key=2)])
    plex = Plex(Settings(url=URL, token="token"))
    videos = plex.search(Criteria())
    del fake.items["1"]

    # when
    keys = [item.video.ratingKey for item in plex.with_streams(videos)]

    # then
    assert keys == [2]
    assert caplog.messages == ["Skipping videos that Plex no longer has: 1"]


def test_same_title_is_read_one_time(fake_plex: FakePlexFactory, monkeypatch: pytest.MonkeyPatch) -> None:
    # given
    titles: list[str] = []

    def record(title: str, options: dict[str, typing.Any]) -> typing.Any:
        titles.append(title)
        return trakit(title, options)

    monkeypatch.setattr(api, "trakit", record)
    # no other test has this title, so it is not in the cache
    streams = [audio("ja", 1, extendedDisplayTitle="Japanese (one time)")]
    fake_plex(items=[video(part(*streams, part_id=n), rating_key=n) for n in (1, 2)])

    # when
    run(Criteria(), preferences(WatchingPreference.ORIGINAL, "en"))

    # then
    assert titles == ["Japanese (one time)"]


def test_two_searches_that_find_the_same_video(fake_plex: FakePlexFactory) -> None:
    # given
    fake = fake_plex("movie_1")
    fake.answer({"title": "Movie 1"}, [1])
    criteria = Criteria(titles=[Title.from_string("Movie 1 (2017)"), Title.from_string("Movie 1 (2018)")])

    # when
    videos = Plex(Settings(url=URL, token="token")).search(criteria)

    # then
    assert len(fake.searches) == 2
    assert len(videos) == 1


def test_unknown_request_fails(fake_plex: FakePlexFactory) -> None:
    # given
    fake = fake_plex("movie_1")

    # when
    with pytest.raises(AssertionError, match="no route for GET /library/onDeck"):
        fake.get(f"{URL}/library/onDeck")


@pytest.mark.parametrize(
    ("options", "expected"),
    [
        pytest.param({}, [subtitle(1, 0)], id="no subtitle"),
        pytest.param({"force_subtitles": True}, [subtitle(1, 4)], id="force subtitles"),
        pytest.param({"keep_selected_subtitle": True}, [], id="keep selected subtitle"),
    ],
)
def test_subtitle_options(fake_plex: FakePlexFactory, options: dict[str, typing.Any], expected: list[Request]) -> None:
    # given
    streams = [audio("en", 1, selected=True), subtitle_stream("pt", 2, selected=True), subtitle_stream("en", 3)]
    fake = fake_plex(items=[video(part(*streams))])

    # when
    run(Criteria(), preferences(WatchingPreference.DUBBED, "en", **options))

    # then
    assert fake.puts == expected


@pytest.mark.parametrize(("language", "track"), [("en", "en-US"), ("no", "nb")])
def test_audio_that_matches_the_language_needs_no_subtitle(
    fake_plex: FakePlexFactory, language: str, track: str
) -> None:
    # given
    streams = [audio(track, 1, selected=True), subtitle_stream("pt", 2, selected=True), subtitle_stream(language, 3)]
    fake = fake_plex(items=[video(part(*streams))])

    # when
    run(Criteria(), preferences(WatchingPreference.DUBBED, language))

    # then
    assert fake.puts == [subtitle(1, 0)]


@pytest.mark.parametrize(
    ("selected", "options", "expected"),
    [
        pytest.param(False, {}, [], id="nothing selected"),
        pytest.param(True, {}, [subtitle(1, 0)], id="remove the selection"),
        pytest.param(True, {"force_subtitles": True}, [subtitle(1, 0)], id="force subtitles"),
        pytest.param(True, {"keep_selected_subtitle": True}, [], id="keep selected subtitle"),
    ],
)
def test_no_subtitle_in_the_language(
    fake_plex: FakePlexFactory, selected: bool, options: dict[str, typing.Any], expected: list[Request]
) -> None:
    # given
    streams = [audio("en", 1, selected=True), subtitle_stream("de", 2, selected=selected)]
    fake = fake_plex(items=[video(part(*streams))])

    # when
    changes = run(Criteria(), preferences(WatchingPreference.ORIGINAL, "pt-BR", **options))

    # then
    assert fake.puts == expected
    assert changes == len(expected)


def test_commentary_in_the_language_keeps_the_subtitle(fake_plex: FakePlexFactory) -> None:
    # given
    streams = [
        video_stream("ja"),
        audio("ja", 1, selected=True),
        audio("en", 2, title="Commentary"),
        subtitle_stream("en", 3, selected=True),
    ]
    fake = fake_plex(items=[video(part(*streams))])

    # when
    run(Criteria(), preferences(WatchingPreference.DUBBED, "en"))

    # then
    assert fake.puts == []


@pytest.mark.parametrize(("language", "track"), [("pt-BR", "pt-PT"), ("en-US", "en")])
def test_audio_that_does_not_match_the_country_needs_a_subtitle(
    fake_plex: FakePlexFactory, language: str, track: str
) -> None:
    # given
    fake = fake_plex(items=[video(part(audio(track, 1, selected=True), subtitle_stream(language, 2)))])

    # when
    run(Criteria(), preferences(WatchingPreference.DUBBED, language))

    # then
    assert fake.puts == [subtitle(1, 3)]
