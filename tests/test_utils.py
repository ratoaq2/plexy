import typing

import plexapi.media
import pytest
from mockito import mock

from plexy.utils import get_expected_languages, get_title


@pytest.mark.parametrize(
    "values, expected",
    [
        (
            {"title": "a", "displayTitle": "a title", "extendedDisplayTitle": "an extended title"},
            "an extended title a title",
        ),
        ({"title": "a title", "displayTitle": "short", "extendedDisplayTitle": None}, "a title short"),
        ({"title": "abcde", "displayTitle": "title", "extendedDisplayTitle": None}, "title abcde"),
        (
            {"title": "SDH", "displayTitle": "English (SRT)", "extendedDisplayTitle": "SDH - English (SRT)"},
            "SDH - English (SRT)",
        ),
        ({"title": "SDH", "displayTitle": "Portuguese", "extendedDisplayTitle": None}, "Portuguese SDH"),
        (
            {
                "title": None,
                "displayTitle": "English (EAC3 8 Channels (FL+FR+SL+SR) + Atmos)",
                "extendedDisplayTitle": None,
            },
            "English (EAC3  + Atmos)",
        ),
        ({"title": None, "displayTitle": None, "extendedDisplayTitle": None}, None),
    ],
)
def test_get_title(values: typing.Mapping[str, str | None], expected: str | None) -> None:
    # given
    stream = mock(values, spec=plexapi.media.MediaPartStream)

    # when
    actual = get_title(stream)

    # then
    assert actual == expected


@pytest.mark.parametrize(
    "values, expected",
    [
        ({"languageCode": "eng", "language": "English", "languageTag": "en"}, ["en"]),
        ({"languageCode": "por", "language": "Portuguese", "languageTag": "pt"}, ["pt"]),
        ({"languageCode": "por", "language": "Portuguese", "languageTag": "pt-BR"}, ["pt-BR"]),
        ({"languageCode": None, "language": "Portuguese", "languageTag": None}, ["pt"]),
        ({"languageCode": None, "language": None, "languageTag": None}, []),
    ],
)
def test_get_expected_languages(values: typing.Mapping[str, str | None], expected: list[str]) -> None:
    # given
    stream = mock(values, spec=plexapi.media.MediaPartStream)

    # when
    actual = get_expected_languages(stream)

    # then
    assert [str(language) for language in actual] == expected
