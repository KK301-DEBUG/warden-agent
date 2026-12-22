from dates import is_leap_year


def test_leap():
    assert is_leap_year(2024) and is_leap_year(2000)
    assert not is_leap_year(2023) and not is_leap_year(1900) and not is_leap_year(2100)
