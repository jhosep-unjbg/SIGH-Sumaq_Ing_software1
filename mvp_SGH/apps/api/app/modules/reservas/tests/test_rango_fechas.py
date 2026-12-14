"""Pruebas del value object de solape de rangos (medio abierto [inicio, fin))."""

from datetime import date

import pytest

from app.modules.reservas.domain.value_objects.rango_fechas import RangoFechas


def test_solape_parcial():
    a = RangoFechas(date(2030, 12, 1), date(2030, 12, 5))
    b = RangoFechas(date(2030, 12, 4), date(2030, 12, 8))
    assert a.solapa_con(b)
    assert b.solapa_con(a)


def test_solape_total_contenido():
    exterior = RangoFechas(date(2030, 12, 1), date(2030, 12, 10))
    interior = RangoFechas(date(2030, 12, 3), date(2030, 12, 5))
    assert exterior.solapa_con(interior)
    assert interior.solapa_con(exterior)


def test_sin_solape_contiguos():
    """La noche de salida no se contabiliza: [1,5) y [5,8) son compatibles."""
    a = RangoFechas(date(2030, 12, 1), date(2030, 12, 5))
    b = RangoFechas(date(2030, 12, 5), date(2030, 12, 8))
    assert not a.solapa_con(b)
    assert not b.solapa_con(a)


def test_sin_solape_separados():
    a = RangoFechas(date(2030, 12, 1), date(2030, 12, 3))
    b = RangoFechas(date(2030, 12, 5), date(2030, 12, 8))
    assert not a.solapa_con(b)


def test_mismo_rango_solapa():
    a = RangoFechas(date(2030, 12, 1), date(2030, 12, 5))
    b = RangoFechas(date(2030, 12, 1), date(2030, 12, 5))
    assert a.solapa_con(b)


def test_rango_invalido():
    with pytest.raises(ValueError):
        RangoFechas(date(2030, 12, 5), date(2030, 12, 5))


def test_noches():
    assert RangoFechas(date(2030, 12, 1), date(2030, 12, 5)).noches() == 4
