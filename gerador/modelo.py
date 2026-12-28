"""O formato em que toda fonte (Datasphere ou simulada) entrega os dados."""

from typing import NamedTuple


class ErroNosDados(Exception):
    """A fonte entregou algo incompleto ou que não fecha."""


class Venda(NamedTuple):
    """Total de um produto para um cliente num dia, por status da nota."""

    cliente: str
    produto: str
    status: str  # "A" = Acertado, "E" = Em Aberto
    volume_cx_fisica: float
    volume_convertido: float
    qtde_unidade: float


class Cliente(NamedTuple):
    nome: str
    segmento: str
    rota: str
    gc: str
    key_account: str


class Cadastro(NamedTuple):
    nome: str
    key_account: str
    rota: str
    gc: str
    ativo: bool


class Produto(NamedTuple):
    nome: str
    especie: str
    marca: str
    embalagem: str
    agrupadores: list[str]
