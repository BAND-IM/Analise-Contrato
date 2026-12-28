"""Testes automáticos, sem internet. Rode com: python -m pytest"""

from datetime import date, timedelta

import pytest
from cryptography.exceptions import InvalidTag

from gerador import mapeamento as m
from gerador.api import Api, _atualizar_clientes, atualizar, dias_a_carregar
from gerador.datasphere import FonteDatasphere
from gerador.modelo import Cadastro, ErroNosDados
from gerador.simulado import FonteSimulada
from odata.cliente import ErroOData

HOJE = date(2026, 12, 22)
INICIO = date(2026, 12, 1)


def carregar(pasta, fonte=None, senha="senha", minutos=5, reprocessar=3):
    api = Api(pasta, senha)
    return api, atualizar(api, fonte or FonteSimulada(), HOJE, INICIO, reprocessar, minutos)


def test_grava_criptografado_e_abre_so_com_a_senha(tmp_path):
    api, (feitos, falhas) = carregar(tmp_path)
    assert (feitos, falhas) == (21, 0)  # 01/12 a 21/12: hoje fica de fora
    bruto = (tmp_path / "catalogo.bin").read_bytes()
    assert b"FICTICIO" not in bruto
    assert Api(tmp_path, "senha").catalogo["clientes"]["9000001"][0] == "MERCADO FICTICIO 1"
    with pytest.raises(InvalidTag):
        Api(tmp_path, "outra")


def test_rodada_seguinte_nao_regrava_o_que_nao_mudou(tmp_path):
    carregar(tmp_path)
    antes = {p: p.read_bytes() for p in tmp_path.rglob("*.bin")}
    _, (feitos, _) = carregar(tmp_path)
    assert feitos == 3  # só os dias recentes são consultados de novo
    assert {p: p.read_bytes() for p in tmp_path.rglob("*.bin")} == antes


def test_dia_com_falha_fica_pendente_e_os_outros_entram(tmp_path):
    class FonteInstavel(FonteSimulada):
        def vendas_do_dia(self, dia):
            if dia.day == 10:
                raise ErroOData("fora do ar", 500)
            return super().vendas_do_dia(dia)

    api, resultado = carregar(tmp_path, FonteInstavel())
    assert resultado == (20, 1)
    assert "2026-12-10" not in api.catalogo["dias"]
    pendentes = dias_a_carregar(set(api.catalogo["dias"]), HOJE, INICIO, reprocessar=0)
    assert pendentes == [date(2026, 12, 10)]


def test_dia_que_perdeu_uma_gerencia_apaga_o_arquivo_antigo(tmp_path):
    api, _ = carregar(tmp_path)
    dia = HOJE - timedelta(days=1)
    vendas, _ = FonteSimulada().vendas_do_dia(dia)
    del vendas["gc_x2"]
    api.gravar_dia(dia, vendas)
    assert [p.stem for p in (tmp_path / "vendas" / dia.isoformat()).iterdir()] == ["gc_x1"]


def test_loja_ativa_sem_compra_entra_no_catalogo_e_a_inativa_nao(tmp_path):
    api, _ = carregar(tmp_path)
    assert api.catalogo["clientes"]["9000005"][0] == "LOJA QUE NAO COMPROU"
    assert "9000006" not in api.catalogo["clientes"]


def test_rota_e_gerencia_do_cadastro_valem_para_quem_nao_comprou_de_novo(tmp_path):
    api, _ = carregar(tmp_path)
    cadastro = {"9000001": Cadastro("NOVO NOME", "REDE NOVA", "EVP", "GC. X9", True),
                "9000002": Cadastro("SEM ROTA", "REDE NOVA", "", "", True)}
    _atualizar_clientes(api, {}, cadastro)
    assert api.catalogo["clientes"]["9000001"] == ["NOVO NOME", "SEG A", "EVP", "GC. X9", "REDE NOVA"]
    assert api.catalogo["clientes"]["9000002"][2:4] == ["X02", "GC. X2"]


# ---------- Datasphere (com uma conexão falsa no lugar da rede) ----------
class ConexaoFalsa:
    def __init__(self, total=3.5):
        self.total = total
        self.filtros = []

    def tipo(self, objeto, coluna):
        return "Edm.Date"

    def linhas(self, objeto, select, filtro=None):
        self.filtros.append(filtro)
        if m.AGRUPADOR in select:
            return [
                {m.PRODUTO: "0101", m.AGRUPADOR: "Refrigerantes"},
                {m.PRODUTO: "0101", m.AGRUPADOR: "Individuais"},
            ]
        if m.MARCA in select:
            return [{m.PRODUTO: "0101", m.NOME_PRODUTO: "REFRI", m.MARCA: "--"}]
        if m.CLIENTE not in select:
            return [{m.GC: "Gc. It_Mo", m.VOLUME_CX_FISICA: 3, m.VOLUME_CONVERTIDO: self.total}]
        venda = {m.CLIENTE: "0001234567", m.PRODUTO: "0101", m.SEGMENTO: "AS 1-4", m.ROTA: "R23",
                 m.UNIDADES_POR_CAIXA: "6"}
        return [
            {**venda, m.STATUS_NOTA: "Acertado", m.VOLUME_CX_FISICA: "1", m.VOLUME_CONVERTIDO: "1.5"},
            {**venda, m.STATUS_NOTA: "Em Aberto", m.VOLUME_CX_FISICA: "2", m.VOLUME_CONVERTIDO: "2"},
        ]

    def em_paralelo(self, tarefas):
        return {nome: self.linhas(*args) for nome, args in tarefas.items()}


def test_le_um_dia_do_datasphere():
    con = ConexaoFalsa()
    vendas, clientes = FonteDatasphere(con).vendas_do_dia(date(2026, 12, 21))
    assert [tuple(v) for v in vendas["gc_it_mo"]] == [
        ("1234567", "101", "A", 1, 1.5, 6),
        ("1234567", "101", "E", 2, 2, 12),
    ]
    assert clientes["1234567"].rota == "R23"
    assert con.filtros[1] == (
        "(DATA_MOVIMENTO eq 2026-12-21 and (NF_STATUS_Nota_Fiscal eq 'Acertado' or "
        "NF_STATUS_Nota_Fiscal eq 'Em Aberto')) and "
        "DS_GERENCIA_COMERCIAL__Cliente eq 'Gc. It_Mo'"
    )


def test_recusa_dia_que_nao_fecha_com_o_total():
    with pytest.raises(ErroNosDados, match="não fecha com o total"):
        FonteDatasphere(ConexaoFalsa(total=7)).vendas_do_dia(date(2026, 12, 21))


def test_produto_em_varios_agrupadores_aparece_uma_vez():
    produtos = FonteDatasphere(ConexaoFalsa()).produtos(INICIO, HOJE)
    assert list(produtos) == ["101"]
    assert produtos["101"].agrupadores == ["Individuais", "Refrigerantes"]
    assert produtos["101"].marca == ""
