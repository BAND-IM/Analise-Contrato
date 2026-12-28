"""Gera os arquivos da API.

Fictício, para testar na sua máquina:   python -m scripts.gerar --simulado
Real (usado pelo GitHub Actions):       python -m scripts.gerar
"""

import argparse
import logging
import os
import shutil
import sys
from datetime import date, datetime
from pathlib import Path

from cryptography.exceptions import InvalidTag

from gerador.api import BRASILIA, Api, atualizar
from gerador.datasphere import FonteDatasphere
from gerador.modelo import ErroNosDados
from gerador.simulado import FonteSimulada
from odata.config import carregar_config
from odata.consulta import Consulta

RAIZ = Path(__file__).resolve().parent.parent
INICIO_DAS_VENDAS = date(2025, 1, 1)
SENHA_DE_TESTE = "teste"
TAMANHO_MINIMO_DA_SENHA = 16


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--simulado", action="store_true", help="dados fictícios")
    parser.add_argument("--inicio", type=date.fromisoformat, help="AAAA-MM-DD")
    parser.add_argument("--reprocessar", type=int, default=35, help="dias recentes")
    parser.add_argument("--minutos", type=float, default=45, help="tempo máximo")
    parser.add_argument("--recomecar", action="store_true",
                        help="apaga o que foi gerado (use ao trocar a senha)")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

    hoje = datetime.now(BRASILIA).date()
    inicio = args.inicio or INICIO_DAS_VENDAS

    if args.simulado:
        # Pasta separada: dado fictício nunca se mistura com o real.
        site = RAIZ / "site-teste"
        shutil.rmtree(site, ignore_errors=True)
        shutil.copytree(RAIZ / "site", site, ignore=shutil.ignore_patterns("api"))
        fonte, senha = FonteSimulada(), SENHA_DE_TESTE
    else:
        site = RAIZ / "site"
        fonte = FonteDatasphere(Consulta(carregar_config()))
        senha = os.environ.get("SENHA_RELATORIO", "")
        if len(senha) < TAMANHO_MINIMO_DA_SENHA:
            raise ErroNosDados(
                f"SENHA_RELATORIO precisa de {TAMANHO_MINIMO_DA_SENHA} caracteres ou mais"
            )

    pasta = site / "api" / "v1"
    if args.recomecar:
        shutil.rmtree(pasta, ignore_errors=True)
    try:
        api = Api(pasta, senha, ficticio=args.simulado)
    except InvalidTag:
        raise ErroNosDados(
            "A senha mudou: rode com --recomecar para gerar tudo de novo"
        ) from None

    feitos, falhas = atualizar(
        api, fonte, hoje, inicio, args.reprocessar, args.minutos
    )
    print(f"{feitos} dia(s) carregado(s), {falhas} com falha.")
    if args.simulado:
        print(f"Senha de teste: {SENHA_DE_TESTE}")
    return 1 if falhas and not feitos else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except ErroNosDados as erro:
        sys.exit(f"ERRO: {erro}")
