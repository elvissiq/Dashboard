"""Montagem das tabelas de comparação entre análises."""
from datetime import date, datetime

import pandas as pd


def rotulo_analise(a: dict) -> str:
    criado = datetime.fromisoformat(a["criado_em"]).strftime("%d/%m/%Y %H:%M")
    di = date.fromisoformat(a["data_inicio"]).strftime("%d/%m/%y")
    df = date.fromisoformat(a["data_fim"]).strftime("%d/%m/%y")
    desc = f" – {a['descricao']}" if a.get("descricao") else ""
    return f"#{a['analise_id'] if 'analise_id' in a else a['id']} · {criado} ({di} a {df}){desc}"


def matriz(itens: list[dict]) -> pd.DataFrame:
    """Linhas = tabelas, colunas = análises (em ordem cronológica), valores = quantidade."""
    if not itens:
        return pd.DataFrame()
    df = pd.DataFrame(itens)
    df["Análise"] = df.apply(lambda r: rotulo_analise(r.to_dict()), axis=1)
    df["Tabela"] = df["nome"].fillna(df["tabela"]) + " (" + df["tabela"] + ")"
    ordem = df.sort_values(["criado_em", "analise_id"])["Análise"].drop_duplicates().tolist()
    pv = df.pivot_table(index="Tabela", columns="Análise", values="quantidade", aggfunc="sum")
    return pv.reindex(columns=ordem)


def diferenca(pv: pd.DataFrame, base: str, comparada: str) -> pd.DataFrame:
    """Variação de cada tabela entre a análise base e a comparada."""
    out = pd.DataFrame({
        "Tabela": pv.index,
        "Base": pv[base].values,
        "Comparada": pv[comparada].values,
    })
    out["Variação"] = out["Comparada"] - out["Base"]
    out["Variação %"] = out.apply(
        lambda r: (r["Variação"] / r["Base"] * 100) if pd.notna(r["Base"]) and r["Base"] not in (0,) and pd.notna(r["Comparada"]) else None,
        axis=1,
    )
    return out.sort_values("Variação", ascending=False, na_position="last").reset_index(drop=True)
