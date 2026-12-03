"""Behavioral tests for the Danfoss Ally room-planning rules."""

from datetime import UTC, datetime, timedelta

from custom_components.danfoss_ally_coordinator.planner import (
    SyncRecord,
    TemperatureReading,
    average_temperature_celsius,
    count_valid_readings,
    desired_local_calibration,
    should_push_temperature,
)


def test_average_temperature_uses_all_numeric_sources_whatever_their_age() -> None:
    """Age plays no part: HA's availability decides; Fahrenheit is converted first."""
    readings = (
        TemperatureReading("sensor.wall", 20.0, "°C"),
        TemperatureReading("sensor.air", 69.8, "°F"),
        TemperatureReading("sensor.invalid", None, "°C"),
        TemperatureReading("sensor.no_unit", 25.0, None),
    )

    assert average_temperature_celsius(readings) == 20.5
    assert count_valid_readings(readings) == 2


def test_temperature_sync_respects_vendor_cadence_but_refreshes_before_expiry() -> None:
    """A valve receives neither noisy writes nor an external-sensor expiry."""
    now = datetime(2026, 10, 9, 12, 0, tzinfo=UTC)
    last = SyncRecord(value=20.0, succeeded_at=now - timedelta(minutes=10))

    assert not should_push_temperature(
        value=20.0,
        last_sync=last,
        now=now,
        covered=False,
    )
    assert not should_push_temperature(
        value=20.2,
        last_sync=last,
        now=now,
        covered=False,
    )
    assert should_push_temperature(
        value=20.2,
        last_sync=SyncRecord(20.0, now - timedelta(minutes=30)),
        now=now,
        covered=False,
    )
    assert should_push_temperature(
        value=20.0,
        last_sync=SyncRecord(20.0, now - timedelta(hours=2, minutes=46)),
        now=now,
        covered=False,
    )


def test_covered_cadence_refreshes_inside_the_35_minute_lease() -> None:
    """With a 5-minute evaluation tick, the covered lease is refreshed by 30 min."""
    now = datetime(2026, 10, 9, 12, 0, tzinfo=UTC)
    assert not should_push_temperature(
        value=20.0,
        last_sync=SyncRecord(20.0, now - timedelta(minutes=24)),
        now=now,
        covered=True,
    )
    assert should_push_temperature(
        value=20.0,
        last_sync=SyncRecord(20.0, now - timedelta(minutes=25)),
        now=now,
        covered=True,
    )
    assert not should_push_temperature(
        value=20.2,
        last_sync=SyncRecord(20.0, now - timedelta(minutes=4)),
        now=now,
        covered=True,
    )
    assert should_push_temperature(
        value=20.2,
        last_sync=SyncRecord(20.0, now - timedelta(minutes=5)),
        now=now,
        covered=True,
    )


def test_calibration_adds_measured_gap_to_existing_offset_with_device_limits() -> None:
    assert (
        desired_local_calibration(
            room_temperature=21.8, valve_temperature=21.0, current_offset=0.0
        )
        == 0.8
    )
    assert (
        desired_local_calibration(
            room_temperature=21.8, valve_temperature=21.0, current_offset=2.2
        )
        == 2.5
    )
    assert (
        desired_local_calibration(
            room_temperature=20.0, valve_temperature=21.0, current_offset=-2.2
        )
        == -2.5
    )
    assert (
        desired_local_calibration(
            room_temperature=21.8,
            valve_temperature=21.0,
            current_offset=0.0,
            minimum=-0.5,
            maximum=0.5,
        )
        == 0.5
    )


def test_a_change_of_exactly_0_1_degrees_counts_despite_float_rounding() -> None:
    now = datetime(2026, 10, 9, 12, 0, tzinfo=UTC)
    last = SyncRecord(value=23.2, succeeded_at=now - timedelta(minutes=6))
    assert should_push_temperature(value=23.1, last_sync=last, now=now, covered=True)
