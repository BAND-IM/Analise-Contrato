// REGRAS: filtros e somas do relatório. Não mexe na tela.

// Filtros. "de" diz se o campo é do cliente ou do produto; "valores", o que comparar.
export const FILTROS = [
  { id: "gerencia", nome: "Gerência", de: "cliente", valores: (c) => [c.gc] },
  { id: "keyAccount", nome: "Key account", de: "cliente", valores: (c) => [c.keyAccount] },
  { id: "pv", nome: "PV (cód. cliente)", de: "cliente", valores: (c) => [c.codigo], rotulo: (c) => c.nome },
  { id: "marca", nome: "Marca", de: "produto", valores: (p) => [p.marca] },
  { id: "especie", nome: "Espécie", de: "produto", valores: (p) => [p.especie] },
  { id: "codigo", nome: "Cód. produto", de: "produto", valores: (p) => [p.codigo], rotulo: (p) => p.nome },
  { id: "embalagem", nome: "Embalagem", de: "produto", valores: (p) => [p.embalagem] },
  { id: "agrupador", nome: "Agrupador", de: "produto", valores: (p) => p.agrupadores },
];

export function lerCatalogo(bruto) {
  const clientes = new Map(
    Object.entries(bruto.clientes).map(([codigo, [nome, segmento, rota, gc, keyAccount]]) => [
      codigo, { codigo, nome, segmento, rota, gc, keyAccount },
    ]),
  );
  const produtos = new Map(
    Object.entries(bruto.produtos).map(([codigo, [nome, especie, marca, embalagem, agrupadores]]) => [
      codigo, { codigo, nome, especie, marca, embalagem, agrupadores },
    ]),
  );
  return { clientes, produtos, dias: bruto.dias };
}

// Dentro de um filtro vale qualquer valor (OU); entre filtros, todos (E).
export function atende(item, de, escolhas) {
  return FILTROS.filter((f) => f.de === de && escolhas[f.id].size).every((f) =>
    f.valores(item).some((valor) => escolhas[f.id].has(valor)),
  );
}

// Dias do período que não foram carregados: o relatório avisa em vez de omitir.
export function diasDoPeriodo(dias, inicio, fim) {
  const carregados = [];
  const faltando = [];
  for (let dia = new Date(inicio + "T12:00:00Z"); ; dia.setUTCDate(dia.getUTCDate() + 1)) {
    const texto = dia.toISOString().slice(0, 10);
    if (texto > fim) return { carregados, faltando };
    (texto in dias ? carregados : faltando).push(texto);
  }
}

export function montar(linhas, catalogo, escolhas, status) {
  const clientes = new Set();
  const produtos = new Map();
  const especies = new Map();
  const semDescricao = new Set();

  for (const [cliente, produto, statusDaLinha, ...medidas] of linhas) {
    if (!status.includes(statusDaLinha)) continue;
    const dadosCliente = catalogo.clientes.get(cliente);
    let dadosProduto = catalogo.produtos.get(produto);
    if (!dadosProduto) {
      dadosProduto = { codigo: produto, nome: "", especie: "", marca: "", embalagem: "", agrupadores: [] };
      semDescricao.add(produto);
    }
    if (!atende(dadosCliente, "cliente", escolhas)) continue;
    if (!atende(dadosProduto, "produto", escolhas)) continue;

    clientes.add(dadosCliente);
    somar(produtos, produto, dadosProduto, medidas);
    somar(especies, dadosProduto.especie, dadosProduto.especie, medidas);
  }

  const ordem = (a, b) => a.localeCompare(b, "pt-BR", { numeric: true });
  const listaClientes = [...clientes].sort((a, b) => ordem(a.codigo, b.codigo));
  const contas = new Map(listaClientes.map((c) => [`${c.gc}|${c.keyAccount}`, c]));
  return {
    clientes: listaClientes,
    contas: [...contas.values()].sort((a, b) => ordem(a.gc, b.gc) || ordem(a.keyAccount, b.keyAccount)),
    produtos: [...produtos.values()].sort((a, b) => ordem(a.item.codigo, b.item.codigo)),
    especies: [...especies.values()].sort((a, b) => ordem(a.item, b.item)),
    semDescricao: [...semDescricao],
  };
}

// Uma folha por key account ("ka") ou por PV ("pv"). Loja sem key account tem folha própria.
export function montarFolhas(linhas, catalogo, escolhas, status, por) {
  const grupos = new Map();
  for (const linha of linhas) {
    const { codigo, nome, keyAccount } = catalogo.clientes.get(linha[0]);
    const titulo = por === "ka" && keyAccount ? keyAccount : `${codigo} ${nome}`;
    if (!grupos.has(titulo)) grupos.set(titulo, []);
    grupos.get(titulo).push(linha);
  }
  const foraDaBusca = por === "ka" ? gerenciasFora(catalogo, escolhas.gerencia) : new Map();
  return [...grupos]
    .map(([titulo, doGrupo]) => ({
      titulo,
      gerenciasFora: [...(foraDaBusca.get(titulo) ?? [])].sort(),
      ...montar(doGrupo, catalogo, escolhas, status),
    }))
    .filter((folha) => folha.produtos.length)
    .sort((a, b) => a.titulo.localeCompare(b.titulo, "pt-BR", { numeric: true }));
}

// Key account -> gerências dele que ficaram fora do filtro. A folha avisa que o total é parcial.
function gerenciasFora(catalogo, escolhidas) {
  const fora = new Map();
  if (!escolhidas.size) return fora;
  for (const { keyAccount, gc } of catalogo.clientes.values()) {
    if (!keyAccount || !gc || escolhidas.has(gc)) continue;
    if (!fora.has(keyAccount)) fora.set(keyAccount, new Set());
    fora.get(keyAccount).add(gc);
  }
  return fora;
}

// O que foi pedido nos filtros e não teve venda, em frases prontas para a tela.
export function naoLocalizados(r, folhas, catalogo, escolhas) {
  const usados = (de) => FILTROS.filter((f) => f.de === de && escolhas[f.id].size);
  const descrever = (filtros) =>
    filtros.map((f) => `${f.nome} ${[...escolhas[f.id]].join(" ou ")}`).join(" + ");

  // Filtros que se excluem: um agrupador que não existe naquela marca, por exemplo.
  for (const [de, itens, nome] of [
    ["cliente", catalogo.clientes, "cliente"],
    ["produto", catalogo.produtos, "produto"],
  ]) {
    if (![...itens.values()].some((item) => atende(item, de, escolhas))) {
      return [`Nenhum ${nome} pertence ao mesmo tempo a: ${descrever(usados(de))}.`];
    }
  }

  const frases = [];
  if (usados("cliente").length) {
    const comVenda = new Set(r.clientes);
    const lojas = [...catalogo.clientes.values()]
      .filter((c) => atende(c, "cliente", escolhas) && !comVenda.has(c))
      .map((c) => `${c.codigo} ${c.nome}`);
    if (lojas.length) frases.push(`Loja sem venda localizada: ${resumir(lojas)}.`);
  }
  for (const filtro of usados("produto")) {
    const semVenda = (produtos, valores) =>
      valores.filter((valor) => !produtos.some((p) => filtro.valores(p.item).includes(valor)));
    const pedidos = [...escolhas[filtro.id]];
    const emNenhuma = semVenda(r.produtos, pedidos);
    if (emNenhuma.length) frases.push(`${filtro.nome} sem venda localizada: ${resumir(emNenhuma)}.`);

    // Vendido em uma folha e não em outra: diz em qual faltou.
    const emAlguma = pedidos.filter((valor) => !emNenhuma.includes(valor));
    for (const folha of folhas) {
      const faltou = semVenda(folha.produtos, emAlguma);
      if (faltou.length) frases.push(`${folha.titulo}: ${filtro.nome} sem venda localizada: ${resumir(faltou)}.`);
    }
  }
  return frases;
}

function resumir(lista, maximo = 20) {
  const resto = lista.length - maximo;
  return lista.slice(0, maximo).join(", ") + (resto > 0 ? ` e mais ${resto}` : "");
}

function somar(grupos, chave, item, medidas) {
  const grupo = grupos.get(chave) ?? { item, medidas: [0, 0, 0] };
  medidas.forEach((valor, i) => (grupo.medidas[i] += valor));
  grupos.set(chave, grupo);
}
