"""Investiga de qual coluna vem a rota "EVP". O log é público: só nomes e quantidades."""

from concurrent.futures import ThreadPoolExecutor

from odata.config import carregar_config
from odata.consulta import Consulta
from odata.metadados import ler_metadados
from odata.objetos import ANALITICO, buscar_objeto

V, C = "AM_FAT_BND_MOV_VENDA", "AM_BND_BASE_CLIENTE"
JUNHO = ("DATA_MOVIMENTO ge 2026-06-01 and DATA_MOVIMENTO le 2026-06-30 "
         "and NF_STATUS_Nota_Fiscal eq 'Acertado'")


def main() -> None:
    cfg = carregar_config()
    con = Consulta(cfg)
    base = [c.nome for c in ler_metadados(buscar_objeto(cfg.space, C), ANALITICO).colunas]
    con.url(V)

    def contar(tarefa):
        objeto, cliente, coluna, medida, filtro = tarefa
        try:
            linhas = con.linhas(objeto, [cliente, coluna, medida], filtro)
        except Exception as erro:
            return f"  {objeto} {coluna}: {type(erro).__name__}"
        return (f"  {objeto} {coluna}: {len({x[coluna] for x in linhas})} rotas, "
                f"{sum(x[coluna] == 'EVP' for x in linhas)} clientes com EVP")

    tarefas = [(V, "CD_CLIENTE_Cliente", c, "VL_CXF", JUNHO) for c in (
        "CD_ROTA_Cliente", "CD_ROTA_ATUAL_Cliente", "CD_ROTA_ANTERIOR_Cliente", "CD_ROTA_Vendedor")]
    tarefas += [(C, "CD_CLIENTE", c, "QUANTIDADE", "FL_CORRENTE eq 'S'") for c in base
                if "CD_ROTA" in c and not c.endswith("_T")]
    print("ROTAS")
    with ThreadPoolExecutor(4) as ex:
        print("\n".join(ex.map(contar, tarefas)))


if __name__ == "__main__":
    main()
