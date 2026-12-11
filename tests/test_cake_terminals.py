from datetime import datetime,timedelta,timezone
import pytest
from pydantic import ValidationError
from app.cake_terminals import EventIn,normalized_stamp,digest
def test_terminal_event_requires_explicit_direction_and_no_biometrics():
    data=dict(event_id="1",employee_code="12",direction="in",timestamp="2026-12-11T08:00:00+05:00")
    assert EventIn(**data).direction=="in"
    with pytest.raises(ValidationError):EventIn(**data,face_image="not accepted")
    with pytest.raises(ValidationError):EventIn(**{**data,"direction":"auto"})
def test_terminal_timestamp_and_hash():
    now=datetime.now(timezone.utc)
    assert normalized_stamp(now,now)==now
    with pytest.raises(ValueError):normalized_stamp(now.replace(tzinfo=None),now)
    with pytest.raises(ValueError):normalized_stamp(now-timedelta(days=8),now)
    assert len(digest("sample"))==64
