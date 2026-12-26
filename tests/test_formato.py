"""Números na tela: ponto a cada 3 casas e vírgula no decimal (componente `formato`)."""

from siren.core.formato import numero, reais


def test_milhar_e_decimal():
    assert numero(999) == "999"
    assert numero(1234) == "1.234"
    assert numero(-2500000) == "-2.500.000"
    assert numero(1234.567, 2) == "1.234,57"
    assert numero(80.0, 1, zeros=False) == "80"
    assert numero(1000, 1, zeros=False) == "1.000"
    assert numero(-0.04, 1) == "0,0"


def test_reais():
    assert reais(1234.5) == "R$ 1.234,50"
    assert reais(-80, 0) == "-R$ 80"
