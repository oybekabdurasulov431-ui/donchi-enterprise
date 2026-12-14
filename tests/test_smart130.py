from app.smart130 import weighted_cost,bounds
from datetime import date
def test_cost():
    assert weighted_cost(3,[(10,1000),(10,2000)])==450
    assert weighted_cost(3,[]) is None
def test_day():
    a,b=bounds(date(2026,12,14))
    assert (b-a).total_seconds()==86400
