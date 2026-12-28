"""FONTE FICTÍCIA: mesmos métodos da fonte real, com dados inventados."""

import random
from datetime import date

from gerador.modelo import Cadastro, Cliente, Produto, Venda

CLIENTES = {
    "9000001": Cliente("MERCADO FICTICIO 1", "SEG A", "X01", "GC. X1", "REDE FICTICIA"),
    "9000002": Cliente("MERCADO FICTICIO 2", "SEG B", "X02", "GC. X2", "REDE FICTICIA"),
    "9000003": Cliente("OUTRO FICTICIO", "SEG A", "X01", "GC. X1", "OUTRA REDE"),
    "9000004": Cliente("LOJA SEM REDE", "SEG C", "X03", "GC. X2", ""),
}
# código: (descrição, unidades por caixa, volume convertido por caixa)
PRODUTOS = {
    "9101": (Produto("REFRI ALFA PT 2L CX06", "Refrigerantes", "ALFA", "PET 2L", ["Refrigerantes", "Alfa Tt"]), 6, 2.11),
    "9102": (Produto("REFRI ALFA LT 350ML CX12", "Refrigerantes", "ALFA", "LATA 350ML", ["Refrigerantes", "Alfa Tt", "Individuais"]), 12, 0.74),
    "9103": (Produto("REFRI BETA PT 2L CX06", "Refrigerantes", "BETA", "PET 2L", ["Refrigerantes"]), 6, 2.11),
    "9201": (Produto("AGUA GAMA PT 500ML CX12", "Aguas", "GAMA", "PET 500ML", ["Aguas"]), 12, 1.06),
}


class FonteSimulada:
    def vendas_do_dia(
        self, dia: date
    ) -> tuple[dict[str, list[Venda]], dict[str, Cliente]]:
        if dia.weekday() == 6:  # domingo sem venda
            return {}, {}
        sorteio = random.Random(dia.toordinal())  # o mesmo dia dá sempre o mesmo dado
        vendas: dict[str, list[Venda]] = {}
        for codigo, cliente in CLIENTES.items():
            for produto, (_, unidades, volume) in PRODUTOS.items():
                caixas = sorteio.randint(1, 40)
                if codigo == "9000002" and produto == "9201":
                    continue  # esta loja nunca compra água
                status = "E" if sorteio.random() < 0.1 else "A"
                arquivo = cliente.gc.lower().replace(". ", "_")
                vendas.setdefault(arquivo, []).append(
                    Venda(codigo, produto, status, caixas,
                          round(caixas * volume, 2), caixas * unidades)
                )
        return vendas, dict(CLIENTES)

    def cadastro(self) -> dict[str, Cadastro]:
        cadastro = {
            codigo: Cadastro(c.nome, c.key_account, c.rota, c.gc, ativo=True)
            for codigo, c in CLIENTES.items()
        }
        cadastro["9000005"] = Cadastro("LOJA QUE NAO COMPROU", "REDE FICTICIA", "X09", "GC. X2", True)
        cadastro["9000006"] = Cadastro("LOJA FECHADA", "REDE FICTICIA", "X09", "GC. X2", False)
        return cadastro

    def produtos(self, inicio: date, fim: date) -> dict[str, Produto]:
        return {codigo: produto for codigo, (produto, *_) in PRODUTOS.items()}
