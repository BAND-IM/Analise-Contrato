"""DE-PARA entre os campos do relatório e as colunas do Datasphere.

É o único arquivo a mudar quando descobrirmos o nome de uma coluna.
Conferido no Datasphere em 28/12/2026 (scripts/conferir_modelo.py).
"""

# "Vendas Bandeirantes": tem todos os meses desde 01/2025. O modelo de metas
# (AM_FAT_BND_ANALISE_META), usado nos outros projetos, só guarda parte deles.
OBJ_VENDAS = "AM_FAT_BND_MOV_VENDA"
OBJ_CLIENTES = "AM_BND_BASE_CLIENTE"

# Status da nota que o relatório mostra: código no arquivo -> texto no Datasphere
STATUS = {"A": "Acertado", "E": "Em Aberto"}

# --- Colunas de OBJ_VENDAS ---
DATA = "DATA_MOVIMENTO"
STATUS_NOTA = "NF_STATUS_Nota_Fiscal"
CLIENTE = "CD_CLIENTE_Cliente"
SEGMENTO = "DS_SEGMENTO_Cliente"
ROTA = "CD_ROTA_ATUAL_Cliente"  # "Rota Atual", como no relatório antigo
# Gerência não agrupada: o relatório antigo mostra "GC. PA" separado.
GC = "DS_GERENCIA_COMERCIAL__Cliente"
PRODUTO = "CD_PRODUTO_Produto"
AGRUPADOR = "DS_AGRUPADOR_Agrupador_Prod"

# Cadastro do produto
NOME_PRODUTO = "DS_PRODUTO_Produto"
ESPECIE = "DS_GRUPO_ESPECIE_Produto"
MARCA = "DS_MARCA_Produto"
EMBALAGEM = "DS_EMBALAGEM_Produto"

# Medidas
VOLUME_CX_FISICA = "VL_CXF"  # "Caixa Física"
# TOTAL UN ou LT ou HL: o volume por caixa bate com o do relatório antigo (2L CX06 = 2,1134).
VOLUME_CONVERTIDO = "VL_PADRAO"  # "Volume Padrão"
# O modelo não tem a quantidade de unidades: ela é caixas x unidades por caixa.
UNIDADES_POR_CAIXA = "VL_FATOR_CX_Produto"

# --- Colunas de OBJ_CLIENTES ---
BASE_CLIENTE = "CD_CLIENTE"
BASE_NOME = "NM_NOME_FANTASIA"
BASE_KEY_ACCOUNT = "OM01_KEYACCNUM_T"
BASE_ROTA = "CD_ROTA_ATUAL"
BASE_GC = "DS_GERENCIA_COMERCIAL_ATUAL"
BASE_STATUS = "STATUS_CLIENTE"  # "Ativo" ou outro
BASE_MEDIDA = "QUANTIDADE"  # o modo analítico exige ao menos uma medida
BASE_FILTRO = "FL_CORRENTE eq 'S'"  # a base guarda histórico; só a versão atual
