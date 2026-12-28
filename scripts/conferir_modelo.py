"""Investiga a gerência no cadastro de clientes. O log é público: só colunas e nomes de gerência."""

from odata.config import carregar_config
from odata.consulta import Consulta
from odata.metadados import ler_metadados
from odata.objetos import ANALITICO, buscar_objeto

C, V = "AM_BND_BASE_CLIENTE", "AM_FAT_BND_MOV_VENDA"


def main() -> None:
    cfg = carregar_config()
    con = Consulta(cfg)
    colunas = ler_metadados(buscar_objeto(cfg.space, C), ANALITICO).colunas
    achadas = [c for c in colunas if "GERENCIA" in c.nome or "GC" in c.nome]
    venda = {x["DS_GERENCIA_COMERCIAL__Cliente"] for x in con.linhas(
        V, ["DS_GERENCIA_COMERCIAL__Cliente", "VL_CXF"],
        "DATA_MOVIMENTO ge 2026-06-01 and DATA_MOVIMENTO le 2026-12-27")}
    print("GERENCIAS")
    print("  vendas:", sorted(map(str, venda)))
    for c in achadas:
        if "NOME" in c.nome or "TELEFONE" in c.nome:
            continue
        linhas = con.linhas(C, [c.nome, "QUANTIDADE"], "FL_CORRENTE eq 'S' and STATUS_CLIENTE eq 'Ativo'")
        nomes = {x[c.nome] for x in linhas}
        print(f"  {c.nome} | {c.rotulo}: {len(nomes)} valores; iguais aos das vendas {len(nomes & venda)}; "
              f"fora {sorted(map(str, nomes - venda))[:12]}")


if __name__ == "__main__":
    main()
