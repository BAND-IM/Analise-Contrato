"""Confere o modelo de vendas contra o modelo de metas, usado nos outros projetos.

O log do GitHub Actions é PÚBLICO: aqui só saem nomes, quantidades de linhas,
percentuais de diferença e tempos. Nunca cliente, produto, caixa ou volume.
"""

import time
from datetime import date

from gerador import mapeamento as m
from gerador.datasphere import FonteDatasphere, numero
from odata.cliente import ErroOData
from odata.config import carregar_config
from odata.consulta import Consulta, e, eq

METAS = "AM_FAT_BND_ANALISE_META"
CAIXA_METAS, VOLUME_METAS = "FX_CAIXA_FISICA_FAT", "FX_VOL_PADRAO_FAT"
PALAVRAS = ("VENDA", "BONIF", "TROCA", "COMODATO", "DEVOL", "REMESSA", "DOAC", "TRANSF")


def main() -> None:
    con = Consulta(carregar_config())
    con.url(m.OBJ_VENDAS), con.url(METAS)
    comparar_modelos(con)
    procurar_duplicidade(con)
    listar_operacoes(con)
    medir_carga(con)


def periodo(inicio: str, fim: str, status: str = "Acertado") -> str:
    return e(f"{m.DATA} ge {inicio}", f"{m.DATA} le {fim}", eq(m.STATUS_NOTA, status))


def comparar_modelos(con: Consulta) -> None:
    print("\n1. Vendas x metas, por produto:")
    for inicio, fim in (("2025-11-01", "2025-11-30"), ("2026-08-01", "2026-08-31"),
                        ("2026-11-01", "2026-11-30")):
        filtro = periodo(inicio, fim)
        lidos = con.em_paralelo({
            "v": (m.OBJ_VENDAS, [m.PRODUTO, m.VOLUME_CX_FISICA, m.VOLUME_CONVERTIDO], filtro),
            "m": (METAS, [m.PRODUTO, CAIXA_METAS, VOLUME_METAS], filtro),
        })
        for nome, na_venda, na_meta in (("caixa", m.VOLUME_CX_FISICA, CAIXA_METAS),
                                        ("volume", m.VOLUME_CONVERTIDO, VOLUME_METAS)):
            venda = {x[m.PRODUTO]: numero(x[na_venda]) for x in lidos["v"]}
            meta = {x[m.PRODUTO]: numero(x[na_meta]) for x in lidos["m"]}
            iguais = sum(abs(venda.get(p, 0) - meta.get(p, 0)) < 0.05 for p in venda | meta)
            soma = sum(meta.values())
            diferenca = 100 * (sum(venda.values()) - soma) / soma if soma else None
            print(f"  {inicio[:7]} {nome}: {iguais} de {len(venda | meta)} iguais, "
                  f"diferença do total {diferenca if soma else '-'} %")


def procurar_duplicidade(con: Consulta) -> None:
    filtro = periodo("2026-11-01", "2026-11-30")
    linhas = con.linhas(m.OBJ_VENDAS, [m.PRODUTO, m.AGRUPADOR, m.VOLUME_CX_FISICA], filtro)
    totais = {x[m.PRODUTO]: numero(x[m.VOLUME_CX_FISICA]) for x in
              con.linhas(m.OBJ_VENDAS, [m.PRODUTO, m.VOLUME_CX_FISICA], filtro)}
    partes: dict[str, list[float]] = {}
    for x in linhas:
        partes.setdefault(x[m.PRODUTO], []).append(numero(x[m.VOLUME_CX_FISICA]))
    varios = {p: v for p, v in partes.items() if len(v) > 1}
    um = sum(any(abs(totais[p] - x) < 0.05 for x in v) for p, v in varios.items())
    print(f"\n2. Produtos em mais de um agrupador: {len(varios)}; total sem duplicar: {um}")


def listar_operacoes(con: Consulta) -> None:
    print("\n3. Tipos de operação e fontes nas notas acertadas (11/2026):")
    filtro = periodo("2026-11-01", "2026-11-30")
    linhas = con.linhas(m.OBJ_VENDAS, ["DS_COD_OPER_Nota_Fiscal", m.VOLUME_CX_FISICA], filtro)
    total = sum(numero(x[m.VOLUME_CX_FISICA]) for x in linhas)
    print(f"  {len(linhas)} operações diferentes")
    for palavra in PALAVRAS:
        achadas = [x for x in linhas if palavra in str(x["DS_COD_OPER_Nota_Fiscal"]).upper()]
        parte = sum(numero(x[m.VOLUME_CX_FISICA]) for x in achadas)
        print(f"  com '{palavra}': {len(achadas)}, {100 * parte / total:.1f} % das caixas")
    fontes = con.linhas(m.OBJ_VENDAS, ["FONTE", m.VOLUME_CX_FISICA], filtro)
    print("  fontes:", sorted(str(x["FONTE"]) for x in fontes))


def medir_carga(con: Consulta) -> None:
    print("\n4. Carga pelo gerador, com a conferência do total do dia:")
    fonte = FonteDatasphere(con)
    for dia in (date(2025, 4, 10), date(2026, 5, 13), date(2026, 12, 22)):
        inicio = time.monotonic()
        try:
            vendas, clientes = fonte.vendas_do_dia(dia)
            resumo = f"{sum(map(len, vendas.values()))} linhas, {len(vendas)} gerências"
        except ErroOData as erro:
            resumo = f"erro {erro.status}"
        print(f"  {dia:%d/%m/%Y}: {resumo}, {time.monotonic() - inicio:.0f} s")
    inicio = time.monotonic()
    produtos = fonte.produtos(date(2026, 11, 1), date(2026, 11, 30))
    print(f"  produtos de 11/2026: {len(produtos)}, {time.monotonic() - inicio:.0f} s")
    semanal = fonte.cadastro()
    print(f"  cadastro: {len(semanal)} clientes")


if __name__ == "__main__":
    main()
