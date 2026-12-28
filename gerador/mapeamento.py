"""DE-PARA entre os campos do relatório e as colunas do Datasphere.

É o único arquivo a mudar quando descobrirmos o nome de uma coluna.
None = ainda não sabemos o nome. O gerador para em vez de adivinhar.
"""

# Modelos já usados nos projetos Desempenho de Rotas e Incentivo-Q4
OBJ_VENDAS = "AM_FAT_BND_ANALISE_META"
OBJ_CLIENTES = "AM_BND_BASE_CLIENTE"

# Status da nota que o relatório mostra: código no arquivo -> texto no Datasphere
STATUS = {"A": "Acertado", "E": "Em Aberto"}

# --- Colunas de OBJ_VENDAS ---
DATA = "DATA_MOVIMENTO"
STATUS_NOTA = "NF_STATUS_Nota_Fiscal"
CLIENTE = "CD_CLIENTE"
SEGMENTO = "DS_SEGMENTO_Clien"
ROTA = "CD_ROTA_Clien"
# HIPÓTESE: gerência não agrupada, porque o PDF antigo mostra "GC. PA" separado.
GC = "DS_GERENCIA_COMERCIAL_AT_Clien"
PRODUTO = "CD_PRODUTO_Produto"
AGRUPADOR = "DS_AGRUPADOR_Agrupador_Prod"

# Descrições do produto. Nomes citados no Desempenho de Rotas; falta confirmar
# no Datasphere que o conteúdo é o esperado.
NOME_PRODUTO = "DS_PRODUTO_Produto"
ESPECIE = "DS_GRUPO_ESPECIE_Produto"
MARCA = "DS_MARCA_Produto"
EMBALAGEM = "DS_EMBALAGEM_Produto"

# Medidas
VOLUME_CX_FISICA = None  # candidatas: FX_CAIXA_FISICA_FAT, VL_CXF
# HIPÓTESE: "volume padrão faturado" é a coluna TOTAL UN ou LT ou HL do PDF.
VOLUME_CONVERTIDO = "FX_VOL_PADRAO_FAT"
QTDE_UNIDADE = None

# --- Colunas de OBJ_CLIENTES ---
BASE_CLIENTE = "CD_CLIENTE"
BASE_NOME = "NM_NOME_FANTASIA"
BASE_KEY_ACCOUNT = "OM01_KEYACCNUM_T"
BASE_STATUS = "STATUS_CLIENTE"  # "Ativo" ou outro
BASE_MEDIDA = "QUANTIDADE"  # o modo analítico exige ao menos uma medida
BASE_FILTRO = "FL_CORRENTE eq 'S'"  # a base guarda histórico; só a versão atual
