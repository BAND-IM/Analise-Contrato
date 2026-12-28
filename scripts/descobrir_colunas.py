"""Confere no Datasphere as colunas de gerador/mapeamento.py.

Rode na pasta do projeto, com o .env preenchido:
    python -m scripts.descobrir_colunas

Mostra nomes de colunas e a lista de status, espécies e marcas. Não mostra
cliente nem volume. A lista completa fica em saida/colunas.csv.
"""

import csv
import re
from datetime import date, timedelta

from gerador import mapeamento as m
from gerador.datasphere import literal_data
from odata.cliente import ErroOData
from odata.config import RAIZ_PROJETO, carregar_config
from odata.consulta import Consulta, e
from odata.metadados import ler_metadados
from odata.objetos import ANALITICO, buscar_objeto

PISTAS = re.compile(r"caixa|cxf|f[ií]sic|unid|qtd|quant|esp[eé]cie", re.I)


def main() -> None:
    cfg = carregar_config()
    con = Consulta(cfg)

    destino = RAIZ_PROJETO / "saida" / "colunas.csv"
    destino.parent.mkdir(exist_ok=True)
    existentes = {}
    with destino.open("w", encoding="utf-8-sig", newline="") as arquivo:
        escritor = csv.writer(arquivo, delimiter=";")
        escritor.writerow(["modelo", "coluna", "descricao", "papel", "tipo"])
        for modelo in (m.OBJ_VENDAS, m.OBJ_CLIENTES):
            colunas = ler_metadados(buscar_objeto(cfg.space, modelo), ANALITICO).colunas
            existentes[modelo] = {c.nome for c in colunas}
            print(f"\nCandidatas em {modelo}:")
            for c in colunas:
                escritor.writerow([modelo, c.nome, c.rotulo, c.papel, c.tipo])
                if PISTAS.search(f"{c.nome} {c.rotulo}"):
                    print(f"  {c.nome}  |  {c.rotulo}  |  {c.papel}")

    print("\nColunas que o projeto já usa:")
    for nome, coluna in vars(m).items():
        if nome.isupper() and nome not in ("OBJ_VENDAS", "OBJ_CLIENTES", "STATUS", "BASE_FILTRO"):
            modelo = m.OBJ_CLIENTES if nome.startswith("BASE_") else m.OBJ_VENDAS
            situacao = "FALTA" if coluna is None else (
                "ok" if coluna in existentes[modelo] else "NÃO EXISTE")
            print(f"  {situacao:<11}{nome} = {coluna}")

    ontem = date.today() - timedelta(days=1)
    semana = e(f"{m.DATA} ge {literal_data(con, ontem - timedelta(days=6))}",
               f"{m.DATA} le {literal_data(con, ontem)}")
    print("\nValores na última semana:")
    for coluna in (m.STATUS_NOTA, m.ESPECIE, m.MARCA, m.EMBALAGEM):
        if coluna not in existentes[m.OBJ_VENDAS]:
            continue
        try:
            linhas = con.linhas(m.OBJ_VENDAS, [coluna, m.VOLUME_CONVERTIDO], semana)
            valores = sorted({str(linha.get(coluna)) for linha in linhas})
            print(f"  {coluna}: {', '.join(valores[:40])}")
        except ErroOData as erro:
            print(f"  {coluna}: não consegui ler ({erro.status})")
    print(f"\nLista completa em {destino}")


if __name__ == "__main__":
    main()
