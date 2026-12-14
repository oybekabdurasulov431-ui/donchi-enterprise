from decimal import Decimal
from app.control140 import purchase_total

def test_purchase_total():
    assert purchase_total(Decimal("0.5"),15001)==7501
    assert purchase_total(Decimal("1.5"),12000)==18000
