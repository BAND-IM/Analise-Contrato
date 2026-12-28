"""FONTE REAL: consulta o SAP Datasphere pela API OData (pasta odata/).

A data vai só no $filter, um dia por consulta. O projeto Desempenho de Rotas
mediu que agrupar por data deixa a consulta lenta a ponto de falhar.
"""

import re
from datetime import date

from gerador import mapeamento as m
from gerador.modelo import Cadastro, Cliente, ErroNosDados, Produto, Venda
from odata.consulta import Consulta, e, eq, ou

MEDIDAS = (m.VOLUME_CX_FISICA, m.VOLUME_CONVERTIDO)
TOLERANCIA = 0.05  # diferença aceita por arredondamento, na conferência do dia


class FonteDatasphere:
    def __init__(self, con: Consulta):
        self.con = con
        self.codigo_do_status = {texto: cod for cod, texto in m.STATUS.items()}

    def vendas_do_dia(
        self, dia: date
    ) -> tuple[dict[str, list[Venda]], dict[str, Cliente]]:
        """Vendas do dia separadas por gerência + dados dos clientes que compraram."""
        filtro_dia = e(
            f"{m.DATA} eq {literal_data(self.con, dia)}",
            ou(m.STATUS_NOTA, list(m.STATUS.values())),
        )
        # 1ª consulta, bem pequena: o total de cada gerência no dia.
        totais = self.con.linhas(m.OBJ_VENDAS, [m.GC, *MEDIDAS], filtro_dia)

        # Depois, o detalhe de cada gerência, várias ao mesmo tempo.
        colunas = [m.CLIENTE, m.SEGMENTO, m.ROTA, m.PRODUTO, m.STATUS_NOTA,
                   m.UNIDADES_POR_CAIXA]
        respostas = self.con.em_paralelo(
            {
                str(indice): (
                    m.OBJ_VENDAS,
                    [*colunas, *MEDIDAS],
                    e(filtro_dia, igual(m.GC, total.get(m.GC))),
                )
                for indice, total in enumerate(totais)
            }
        )

        vendas: dict[str, list[Venda]] = {}
        clientes: dict[str, Cliente] = {}
        for indice, total in enumerate(totais):
            gc = texto(total.get(m.GC))
            linhas = respostas[str(indice)]
            self._conferir(dia, gc, total, linhas)
            for linha in linhas:
                cliente = sem_zeros(linha.get(m.CLIENTE))
                caixas, volume = (numero(linha.get(medida)) for medida in MEDIDAS)
                vendas.setdefault(nome_de_arquivo(gc), []).append(
                    Venda(
                        cliente,
                        sem_zeros(linha.get(m.PRODUTO)),
                        self.codigo_do_status[linha[m.STATUS_NOTA]],
                        caixas,
                        volume,
                        round(caixas * numero(linha.get(m.UNIDADES_POR_CAIXA)), 6),
                    )
                )
                clientes[cliente] = Cliente(
                    nome="",
                    segmento=texto(linha.get(m.SEGMENTO)),
                    rota=texto(linha.get(m.ROTA)),
                    gc=gc,
                    key_account="",
                )
        return vendas, clientes

    def _conferir(self, dia: date, gc: str, total: dict, linhas: list[dict]) -> None:
        """O detalhe tem que somar o mesmo que o total pedido à parte."""
        for medida in MEDIDAS:
            esperado = numero(total.get(medida))
            somado = sum(numero(linha.get(medida)) for linha in linhas)
            if abs(esperado - somado) > TOLERANCIA:
                # Sem os valores: o log do GitHub Actions é público.
                raise ErroNosDados(
                    f"{dia:%d/%m/%Y} {gc}: a soma de {medida} não fecha com o total"
                )

    def cadastro(self) -> dict[str, Cadastro]:
        linhas = self.con.linhas(
            m.OBJ_CLIENTES,
            [m.BASE_CLIENTE, m.BASE_NOME, m.BASE_KEY_ACCOUNT, m.BASE_ROTA,
             m.BASE_GC, m.BASE_STATUS, m.BASE_MEDIDA],
            m.BASE_FILTRO,
        )
        return {
            sem_zeros(linha.get(m.BASE_CLIENTE)): Cadastro(
                texto(linha.get(m.BASE_NOME)),
                texto(linha.get(m.BASE_KEY_ACCOUNT)),
                texto(linha.get(m.BASE_ROTA)),
                texto(linha.get(m.BASE_GC)),
                ativo=texto(linha.get(m.BASE_STATUS)) == "Ativo",
            )
            for linha in linhas
        }

    def produtos(self, inicio: date, fim: date) -> dict[str, Produto]:
        """Descrição dos produtos vendidos no período.

        Os agrupadores vêm em consulta separada: um produto está em vários, e
        juntá-los às vendas contaria o mesmo volume mais de uma vez.
        """
        filtro = e(
            f"{m.DATA} ge {literal_data(self.con, inicio)}",
            f"{m.DATA} le {literal_data(self.con, fim)}",
            ou(m.STATUS_NOTA, list(m.STATUS.values())),
        )
        medida = m.VOLUME_CONVERTIDO
        agrupadores: dict[str, set[str]] = {}
        for linha in self.con.linhas(
            m.OBJ_VENDAS, [m.PRODUTO, m.AGRUPADOR, medida], filtro
        ):
            nome = texto(linha.get(m.AGRUPADOR))
            if nome:
                agrupadores.setdefault(sem_zeros(linha.get(m.PRODUTO)), set()).add(nome)

        colunas = [m.PRODUTO, m.NOME_PRODUTO, m.ESPECIE, m.MARCA, m.EMBALAGEM]
        return {
            (codigo := sem_zeros(linha.get(m.PRODUTO))): Produto(
                *(texto(linha.get(coluna)) for coluna in colunas[1:]),
                agrupadores=sorted(agrupadores.get(codigo, ())),
            )
            for linha in self.con.linhas(m.OBJ_VENDAS, [*colunas, medida], filtro)
        }


def texto(valor: object) -> str:
    """Texto limpo. O modelo usa '--' para "sem valor"."""
    limpo = " ".join(str(valor or "").split())
    return "" if limpo == "--" else limpo


def numero(valor: object) -> float:
    return round(float(valor or 0), 6)


def sem_zeros(codigo: object) -> str:
    """O SAP pode guardar 1234567 como '0001234567'."""
    return str(codigo or "").strip().lstrip("0")


def nome_de_arquivo(gc: str) -> str:
    """'Gc. It_Mo' -> 'gc_it_mo'"""
    return re.sub(r"[^a-z0-9]+", "_", gc.lower()).strip("_") or "sem_gc"


def igual(coluna: str, valor: str | None) -> str:
    return f"{coluna} eq null" if valor is None else eq(coluna, valor)


def literal_data(con: Consulta, dia: date) -> str:
    """Escreve a data do jeito que o tipo da coluna exige no $filter."""
    tipo = con.tipo(m.OBJ_VENDAS, m.DATA) or ""
    if "DateTime" in tipo:
        return f"{dia.isoformat()}T00:00:00Z"
    if "Date" in tipo:
        return dia.isoformat()
    raise ErroNosDados(f"{m.DATA} não é uma coluna de data (tipo: {tipo or '?'})")
