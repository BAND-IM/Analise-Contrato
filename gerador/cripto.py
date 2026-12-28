"""Tranca os arquivos publicados. Sem a senha, o conteúdo é ilegível.

senha --PBKDF2--> chave --AES-256-GCM--> arquivo .bin
O navegador faz o caminho inverso em site/js/dados.js.
Arquivo .bin = 12 bytes sorteados (IV) + conteúdo compactado e criptografado.
"""

import gzip
import json
import os

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.hashes import SHA256
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

ITERACOES = 600_000  # deixa lento testar senhas em massa
TAMANHO_IV = 12


class Cofre:
    def __init__(self, senha: str, sal: bytes):
        kdf = PBKDF2HMAC(algorithm=SHA256(), length=32, salt=sal, iterations=ITERACOES)
        self._aes = AESGCM(kdf.derive(senha.encode("utf-8")))

    def trancar(self, conteudo: object) -> bytes:
        texto = json.dumps(conteudo, ensure_ascii=False, separators=(",", ":"))
        iv = os.urandom(TAMANHO_IV)
        return iv + self._aes.encrypt(iv, gzip.compress(texto.encode("utf-8")), None)

    def abrir(self, dados: bytes) -> object:
        """Lança cryptography.exceptions.InvalidTag se a senha for outra."""
        texto = self._aes.decrypt(dados[:TAMANHO_IV], dados[TAMANHO_IV:], None)
        return json.loads(gzip.decompress(texto))
