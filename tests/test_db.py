from datetime import date

from dashboard import db
from dashboard.comparacao import diferenca, matriz


def test_fluxo_cliente_analises_comparacao(tmp_path):
    caminho = str(tmp_path / "t.db")
    db.inicializar(caminho)
    cid = db.criar_cliente("11222333000181", "Acme", "ACME LTDA", "a@b.com", caminho=caminho)
    a1 = db.salvar_analise(cid, date(2026, 1, 1), date(2026, 1, 31), "01", ["Compras"],
                           [{"tabela": "SA2", "nome": "Fornecedores", "quantidade": 10},
                            {"tabela": "SC1", "nome": "Solicitacoes", "quantidade": 0}], "a@b.com", caminho=caminho)
    a2 = db.salvar_analise(cid, date(2026, 2, 1), date(2026, 2, 28), "01", ["Compras"],
                           [{"tabela": "SA2", "nome": "Fornecedores", "quantidade": 15},
                            {"tabela": "SC1", "nome": "Solicitacoes", "quantidade": 4}], "a@b.com", caminho=caminho)
    lista = db.listar_analises(cid, caminho=caminho)
    assert [a["id"] for a in lista] == [a2, a1]
    assert lista[0]["total_registros"] == 19
    assert db.listar_clientes("a@b.com", "acme", caminho=caminho)[0]["total_analises"] == 2

    pv = matriz(db.itens_das_analises([a1, a2], caminho=caminho))
    base, comp = pv.columns
    assert base.startswith(f"#{a1}")
    d = diferenca(pv, base, comp).set_index("Tabela")
    assert d.loc["Fornecedores (SA2)", "Variação"] == 5
    assert d.loc["Fornecedores (SA2)", "Variação %"] == 50
    assert d.loc["Solicitacoes (SC1)", "Variação %"] is None or d["Variação %"].isna()["Solicitacoes (SC1)"]

    db.excluir_cliente(cid, "a@b.com", caminho=caminho)
    assert db.itens_das_analises([a1, a2], caminho=caminho) == []
