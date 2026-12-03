from dashboard import cnpj


def test_valida_cnpj_numerico():
    assert cnpj.validar("11.222.333/0001-81")
    assert not cnpj.validar("11.222.333/0001-82")
    assert not cnpj.validar("00000000000000")
    assert not cnpj.validar("123")


def test_valida_cnpj_alfanumerico():
    # Exemplo oficial da Receita para o CNPJ alfanumérico
    assert cnpj.validar("12.ABC.345/01DE-35")
    assert not cnpj.validar("12.ABC.345/01DE-36")


def test_formatar():
    assert cnpj.formatar("11222333000181") == "11.222.333/0001-81"
