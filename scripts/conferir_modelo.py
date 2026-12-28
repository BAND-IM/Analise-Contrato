"""Responde no Datasphere dúvidas antes de publicar o relatório:

1. Em quais meses há vendas?
2. Quantas unidades tem a caixa de cada produto, e o que é cada medida?
3. O mesmo volume é contado mais de uma vez por causa dos agrupadores?
4. O que há nos meses sem venda acertada?
5. Que outros modelos podem ter o histórico?

O log é público: aqui só saem embalagens, proporções e tempos.
Nenhum cliente, produto, volume ou total.
"""

import re
import time
from datetime import date, timedelta

from gerador import mapeamento as m
from gerador.api import INICIO_DAS_VENDAS
from gerador.datasphere import literal_data, numero, texto
from odata.cliente import ErroOData
from odata.config import carregar_config
from odata.consulta import Consulta, e, eq
from odata.metadados import ler_metadados
from odata.objetos import listar_objetos

FATOR = "VL_FATOR_CX_Produto"
CAIXA = "FX_CAIXA_FISICA_FAT"
CAIXA_2 = "VL_CXF"


def periodo(con: Consulta, inicio: date, fim: date) -> str:
    return e(
        f"{m.DATA} ge {literal_data(con, inicio)}",
        f"{m.DATA} le {literal_data(con, fim)}",
        eq(m.STATUS_NOTA, "Acertado"),
    )


def razao(a: float, b: float) -> str:
    return f"{a / b:.4f}" if b else "-"


def conferir_meses(con: Consulta, ontem: date) -> None:
    print("\n1. Meses com venda acertada (só o dia 10 ao 16 de cada mês):")
    ano, mes = INICIO_DAS_VENDAS.year, INICIO_DAS_VENDAS.month
    while date(ano, mes, 16) <= ontem:
        inicio = time.monotonic()
        try:
            linhas = con.linhas(
                m.OBJ_VENDAS,
                [m.STATUS_NOTA, CAIXA],
                periodo(con, date(ano, mes, 10), date(ano, mes, 16)),
            )
            situacao = "tem" if any(numero(x.get(CAIXA)) for x in linhas) else "SEM VENDA"
        except ErroOData as erro:
            situacao = f"erro {erro.status}"
        print(f"  {mes:02d}/{ano}: {situacao} ({time.monotonic() - inicio:.0f}s)")
        ano, mes = (ano + 1, 1) if mes == 12 else (ano, mes + 1)


def meses_vazios(con: Consulta) -> None:
    """Nos meses sem venda acertada: não há linha nenhuma, ou o status é outro?"""
    print("\n4. O que existe no mês inteiro, sem filtrar status (status: tem caixa?):")
    for ano, mes in ((2025, 1), (2025, 4), (2025, 9), (2025, 10), (2026, 1), (2026, 6), (2026, 7)):
        ultimo = date(ano + mes // 12, mes % 12 + 1, 1) - timedelta(days=1)
        linhas = con.linhas(
            m.OBJ_VENDAS,
            [m.STATUS_NOTA, "FONTE", CAIXA],
            e(
                f"{m.DATA} ge {literal_data(con, date(ano, mes, 1))}",
                f"{m.DATA} le {literal_data(con, ultimo)}",
            ),
        )
        achados = sorted(
            f"{x.get('FONTE')}/{x.get(m.STATUS_NOTA)}: {'sim' if numero(x.get(CAIXA)) else 'não'}"
            for x in linhas
        )
        print(f"  {mes:02d}/{ano}: {'; '.join(achados) or 'nenhuma linha'}")


def outros_modelos(con: Consulta) -> None:
    """Modelos que podem guardar o histórico: os que têm nota fiscal ou caixa física."""
    print("\n5. Modelos do space | colunas de data, nota, caixa ou volume")
    for objeto in listar_objetos(con.cfg.space):
        try:
            colunas = ler_metadados(objeto).nomes_colunas
        except ErroOData as erro:
            print(f"  {objeto.nome} ({objeto.rotulo}): erro {erro.status}")
            continue
        pistas = [c for c in colunas if re.search(r"^DATA|^DT_|NF_STATUS|CXF|CAIXA_F|VOL_PAD", c)]
        print(f"  {objeto.nome} ({objeto.rotulo}): {', '.join(pistas[:14])}")


def conferir_produtos(con: Consulta, filtro: str) -> dict[str, float]:
    linhas = con.linhas(
        m.OBJ_VENDAS,
        [m.PRODUTO, m.NOME_PRODUTO, m.EMBALAGEM, FATOR, CAIXA, CAIXA_2, m.VOLUME_CONVERTIDO],
        filtro,
    )
    iguais = com_cx = 0
    casos: dict[tuple, int] = {}
    for x in linhas:
        caixa = numero(x.get(CAIXA))
        cx = re.search(r"CX\s*0*(\d+)\b", texto(x.get(m.NOME_PRODUTO)))
        if cx:
            com_cx += 1
            iguais += numero(x.get(FATOR)) == float(cx[1])
        caso = (
            texto(x.get(m.EMBALAGEM)),
            cx[1] if cx else "-",
            str(x.get(FATOR)),
            razao(numero(x.get(m.VOLUME_CONVERTIDO)), caixa),
            razao(numero(x.get(CAIXA_2)), caixa),
        )
        casos[caso] = casos.get(caso, 0) + 1
    print("\n2. embalagem | CX no nome | fator | volume padrão/caixa | VL_CXF/caixa | nº de produtos")
    for caso, quantos in sorted(casos.items()):
        print("  " + " | ".join(caso) + f" | {quantos}")
    print(f"  Fator igual ao CX do nome em {iguais} de {com_cx} produtos")
    return {texto(x.get(m.PRODUTO)): numero(x.get(CAIXA)) for x in linhas}


def conferir_duplicidade(con: Consulta, filtro: str, sem_agrupador: dict[str, float]) -> None:
    por_agrupador: dict[str, list[float]] = {}
    for x in con.linhas(m.OBJ_VENDAS, [m.PRODUTO, m.AGRUPADOR, CAIXA], filtro):
        por_agrupador.setdefault(texto(x.get(m.PRODUTO)), []).append(numero(x.get(CAIXA)))
    igual_a_um = igual_a_soma = outros = 0
    for produto, valores in por_agrupador.items():
        total = sem_agrupador.get(produto, 0)
        if len(valores) < 2 or not total:
            continue
        if abs(total - max(valores)) < 0.01:
            igual_a_um += 1
        elif abs(total - sum(valores)) < 0.01:
            igual_a_soma += 1
        else:
            outros += 1
    print("\n3. Produtos que estão em mais de um agrupador:")
    print(f"  total igual ao de UM agrupador (sem duplicar): {igual_a_um}")
    print(f"  total igual à SOMA dos agrupadores (duplica):  {igual_a_soma}")
    print(f"  nenhum dos dois: {outros}")


def main() -> None:
    con = Consulta(carregar_config())
    ontem = date.today() - timedelta(days=1)
    semana = periodo(con, ontem - timedelta(days=6), ontem)
    conferir_meses(con, ontem)
    conferir_duplicidade(con, semana, conferir_produtos(con, semana))
    meses_vazios(con)
    outros_modelos(con)


if __name__ == "__main__":
    main()
