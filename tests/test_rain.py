"""The rain forecast read once for every phone."""

import json
from datetime import datetime, timedelta, timezone

import pytest

from morlaco.sources.rain import FILE, RainSource, is_fresh

NOW = datetime(2026, 12, 11, 19, 30, tzinfo=timezone.utc)  # 14:30 in Cuenca


def _source(hourly):
    return RainSource(lambda url: json.dumps({"hourly": hourly}).encode(), now=lambda: NOW)


def _hourly(times=("2026-12-11T14:00", "2026-12-11T15:00"), chance=(20, 60)):
    return {
        "time": list(times),
        "precipitation_probability": list(chance),
        "precipitation": [0.0] * len(times),
        "uv_index": [1] * len(times),
    }


def test_the_forecast_keeps_the_hours_and_says_when_it_was_made():
    content = _source(_hourly()).fetch().files[FILE]
    assert content["hourly"]["precipitation_probability"] == [20, 60]
    assert "uv_index" not in content["hourly"]
    assert content["metadata"]["generado"] == "2026-12-11T14:30:00-05:00"


@pytest.mark.parametrize(
    "hourly", [_hourly(chance=(20,)), _hourly(times=("2026-12-10T14:00", "x"))]
)
def test_an_incomplete_or_old_forecast_is_not_published(hourly):
    with pytest.raises(ValueError):
        _source(hourly).fetch()


def test_another_forecast_is_asked_for_only_when_the_last_one_gets_old():
    forecast = _source(_hourly()).fetch().files[FILE]
    assert is_fresh(forecast, NOW + timedelta(hours=4))
    assert not is_fresh(forecast, NOW + timedelta(hours=6))
    assert not is_fresh({}, NOW)
