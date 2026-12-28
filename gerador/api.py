"""Monta e grava os arquivos da API (site/api/v1).

index.json                     aberto: o que o navegador precisa para abrir o resto
catalogo.bin                   clientes, produtos e dias carregados
vendas/AAAA-MM-DD/<gc>.bin     vendas de um dia numa gerência
"""

import json
import logging
import os
import time
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from gerador.cripto import ITERACOES, Cofre
from gerador.modelo import Cadastro, Cliente, ErroNosDados
from odata.cliente import ErroOData

log = logging.getLogger(__name__)
BRASILIA = ZoneInfo("America/Sao_Paulo")
INICIO_DAS_VENDAS = date(2026, 6, 1)


class Api:
    def __init__(self, pasta: Path, senha: str, ficticio: bool = False):
        self.pasta = pasta
        self.ficticio = ficticio
        indice = pasta / "index.json"
        if indice.exists():
            sal = bytes.fromhex(json.loads(indice.read_text("utf-8"))["sal"])
        else:
            sal = os.urandom(16)
        self.sal = sal
        self.cofre = Cofre(senha, sal)
        self.catalogo = {"dias": {}, "clientes": {}, "produtos": {}}
        if (pasta / "catalogo.bin").exists():
            self.catalogo = self.cofre.abrir((pasta / "catalogo.bin").read_bytes())

    def gravar_dia(self, dia: date, vendas: dict[str, list]) -> None:
        pasta = self.pasta / "vendas" / dia.isoformat()
        for arquivo in pasta.glob("*.bin"):
            if arquivo.stem not in vendas:
                arquivo.unlink()
        for gc, linhas in vendas.items():
            self._gravar(pasta / f"{gc}.bin", sorted(map(list, linhas)))
        self.catalogo["dias"][dia.isoformat()] = sorted(vendas)

    def gravar_catalogo(self) -> None:
        """Por último, para nunca anunciar um dia que ainda não foi gravado."""
        for parte in self.catalogo:
            self.catalogo[parte] = dict(sorted(self.catalogo[parte].items()))
        self._gravar(self.pasta / "catalogo.bin", self.catalogo)
        indice = {
            "versao": 1,
            "atualizado_em": datetime.now(BRASILIA).isoformat(timespec="minutes"),
            "ficticio": self.ficticio,
            "sal": self.sal.hex(),
            "iteracoes": ITERACOES,
        }
        (self.pasta / "index.json").write_text(json.dumps(indice, indent=2), "utf-8")

    def _gravar(self, caminho: Path, conteudo: object) -> None:
        """Só regrava se mudou: cada gravação vira um arquivo novo no histórico do Git."""
        if caminho.exists() and self.cofre.abrir(caminho.read_bytes()) == json.loads(
            json.dumps(conteudo)
        ):
            return
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_bytes(self.cofre.trancar(conteudo))


def dias_a_carregar(
    carregados: set[str], hoje: date, inicio: date, reprocessar: int
) -> list[date]:
    """Do mais novo ao mais antigo: os recentes (o status da nota muda) e os que faltam."""
    ontem = hoje - timedelta(days=1)
    todos = [ontem - timedelta(days=n) for n in range((ontem - inicio).days + 1)]
    return [
        dia
        for dia in todos
        if (hoje - dia).days <= reprocessar or dia.isoformat() not in carregados
    ]


def atualizar(
    api: Api, fonte, hoje: date, inicio: date, reprocessar: int, minutos: float
) -> tuple[int, int]:
    """Carrega o que falta até acabar o tempo. Devolve (dias carregados, dias com falha)."""
    limite = time.monotonic() + minutos * 60
    pendentes = dias_a_carregar(set(api.catalogo["dias"]), hoje, inicio, reprocessar)
    feitos, falhas = [], 0
    novos: dict[str, Cliente] = {}
    for posicao, dia in enumerate(pendentes):
        if time.monotonic() > limite:
            log.warning("Tempo esgotado: %d dias ficam para a próxima rodada",
                        len(pendentes) - posicao)
            break
        try:
            vendas, clientes = fonte.vendas_do_dia(dia)
        except (ErroOData, ErroNosDados) as erro:
            falhas += 1
            log.warning("%s não carregado: %s", dia.isoformat(), erro)
            continue
        api.gravar_dia(dia, vendas)
        novos = {**clientes, **novos}  # vale o dado do dia mais recente
        feitos.append(dia)
        log.info("%s: %d linhas", dia.isoformat(), sum(map(len, vendas.values())))

    if feitos:
        _atualizar_clientes(api, novos, fonte.cadastro())
        for primeiro, ultimo in meses(feitos):
            for codigo, produto in fonte.produtos(primeiro, ultimo).items():
                antigo = api.catalogo["produtos"].get(codigo)
                agrupadores = set(produto.agrupadores) | set(antigo[4] if antigo else ())
                api.catalogo["produtos"][codigo] = [*produto[:4], sorted(agrupadores)]
        api.gravar_catalogo()
    return len(feitos), falhas


def _atualizar_clientes(
    api: Api, novos: dict[str, Cliente], cadastro: dict[str, Cadastro]
) -> None:
    clientes = api.catalogo["clientes"]
    for codigo, cliente in novos.items():
        antigo = clientes.get(codigo, ["", "", "", "", ""])
        # Cliente fora do cadastro atual mantém o último nome conhecido.
        clientes[codigo] = [antigo[0], cliente.segmento, cliente.rota, cliente.gc, antigo[4]]
    for codigo, atual in cadastro.items():
        if codigo in clientes:
            # O cadastro traz a rota e a gerência atuais mesmo de quem não comprou nos últimos dias.
            cliente = clientes[codigo]
            cliente[0], cliente[4] = atual.nome, atual.key_account
            cliente[2] = atual.rota or cliente[2]
            cliente[3] = atual.gc or cliente[3]
        elif atual.ativo:
            # Loja ativa que nunca comprou: entra para a tela poder dizer isso.
            clientes[codigo] = [atual.nome, "", atual.rota, atual.gc, atual.key_account]


def meses(dias: list[date]) -> list[tuple[date, date]]:
    """Agrupa os dias por mês, do mais antigo ao mais novo: [(primeiro, último), ...]"""
    grupos: dict[tuple[int, int], list[date]] = {}
    for dia in sorted(dias):
        grupos.setdefault((dia.year, dia.month), []).append(dia)
    return [(grupo[0], grupo[-1]) for grupo in grupos.values()]
