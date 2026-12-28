"""Investigação do modelo de vendas. O log é público: só nomes, status e tempos."""

import time
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta

from odata.cliente import ErroOData
from odata.config import carregar_config
from odata.consulta import Consulta
from odata.metadados import ler_metadados
from odata.objetos import ANALITICO, buscar_objeto

V = "AM_FAT_BND_MOV_VENDA"


def main() -> None:
    cfg = carregar_config()
    con = Consulta(cfg)
    colunas = ler_metadados(buscar_objeto(cfg.space, V), ANALITICO).colunas
    print("COLUNAS")
    for c in colunas:
        print(f"  {c.nome} | {c.rotulo} | {c.papel[:3]} | {c.tipo}")
    nomes = [c.nome for c in colunas]
    status = next((n for n in nomes if "NF_STATUS" in n or n.startswith("STATUS_N")), None)
    medida = next((n for n in nomes if n in ("FX_CAIXA_FISICA_FAT", "VL_CXF")), None) or next(
        c.nome for c in colunas if c.papel == "Medida")
    print("status:", status, "medida:", medida)

    def mes(ano: int, m: int) -> str:
        fim = date(ano + m // 12, m % 12 + 1, 1) - timedelta(days=1)
        t = time.monotonic()
        try:
            linhas = con.linhas(V, [x for x in (status, medida) if x],
                                f"DATA_MOVIMENTO ge {ano}-{m:02d}-01 and DATA_MOVIMENTO le {fim}")
            achado = sorted(f"{x.get(status)}={'sim' if x.get(medida) else 'não'}" for x in linhas)
        except ErroOData as erro:
            achado = [f"erro {erro.status}"]
        return f"  {m:02d}/{ano}: {achado or 'nenhuma linha'} ({time.monotonic() - t:.0f}s)"

    con.url(V)
    print("MESES")
    with ThreadPoolExecutor(6) as ex:
        for texto in ex.map(lambda x: mes(*x), [(a, m) for a in (2025, 2026) for m in range(1, 13)]):
            print(texto)


if __name__ == "__main__":
    main()
