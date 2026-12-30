// TELA: senha, filtros, abas e desenho do relatório.

import { abrirTodos, conectar, SenhaIncorreta } from "./dados.js";
import { atende, diasDoPeriodo, FILTROS, lerCatalogo, montar, montarFolhas, naoLocalizados } from "./relatorio.js";

const MAX_SUGESTOES = 50;
const MAX_CLIENTES_NA_TELA = 200;
const MAX_FOLHAS = 100;
const LARGURAS_COM_MEDIDAS = [13, 32, 18, 21, 16];
const NOME_DO_STATUS = { A: "ACERTADO", E: "EM ABERTO", AE: "ACERTADO E EM ABERTO" };

const $ = (seletor) => document.querySelector(seletor);
const escolhas = Object.fromEntries(FILTROS.map((f) => [f.id, new Set()]));

let conexao;
let catalogo;
let consulta; // última busca: { linhas, escolhas, inicio, fim, faltando }
let status = "A";
let folhaPor = "ka"; // "ka": uma folha por key account; "pv": uma por PV

// Cria um elemento. O texto entra como texto, nunca como HTML.
function el(nome, atributos = {}, ...filhos) {
  const elemento = document.createElement(nome);
  for (const [chave, valor] of Object.entries(atributos)) elemento.setAttribute(chave, valor);
  elemento.append(...filhos);
  return elemento;
}

const dataBR = (iso) => iso.split("-").reverse().join("/");
const dataHoraBR = (iso) => `${dataBR(iso.slice(0, 10))}, às ${iso.slice(11, 16)}`;
const numero = (valor, casas) =>
  valor.toLocaleString("pt-BR", { minimumFractionDigits: casas, maximumFractionDigits: casas });
const maiusculo = (texto) => texto.toLocaleUpperCase("pt-BR"); // como no relatório antigo
const simples = (texto) => texto.normalize("NFD").replace(/\p{M}/gu, "").toUpperCase();

// ---------- Entrada ----------
$("#entrada").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const botao = $("#entrada button");
  botao.disabled = true;
  $("#erro-entrada").textContent = "";
  try {
    conexao = await conectar($("#senha").value);
    catalogo = lerCatalogo(conexao.catalogo);
    $("#entrada").hidden = true;
    $("main").hidden = $("#cabecalho").hidden = false;
    $("#atualizado").textContent = `Vendas atualizadas em ${dataHoraBR(conexao.indice.atualizado_em)}`;
    prepararFiltros();
  } catch (erro) {
    $("#erro-entrada").textContent = erro.message;
    if (erro instanceof SenhaIncorreta) $("#senha").select();
  } finally {
    botao.disabled = false;
  }
});

// ---------- Filtros ----------
function prepararFiltros() {
  $("#campos").replaceChildren(...FILTROS.map(criarFiltro));
  const dias = Object.keys(catalogo.dias).sort();
  const [primeiro, ultimo] = [dias[0], dias.at(-1)];
  for (const campo of [$("#inicio"), $("#fim")]) {
    campo.min = primeiro;
    campo.max = ultimo;
  }
  $("#fim").value = ultimo;
  $("#inicio").value = ultimo.slice(0, 8) + "01" < primeiro ? primeiro : ultimo.slice(0, 8) + "01";
  $("#mensagem").textContent = `Vendas carregadas de ${dataBR(primeiro)} a ${dataBR(ultimo)}.`;
}

function criarFiltro(filtro) {
  const opcoes = new Map();
  const itens = filtro.de === "cliente" ? catalogo.clientes : catalogo.produtos;
  for (const item of itens.values()) {
    for (const valor of filtro.valores(item)) {
      if (valor) opcoes.set(valor, filtro.rotulo ? `${valor} - ${filtro.rotulo(item)}` : valor);
    }
  }
  const lista = [...opcoes].sort((a, b) => a[1].localeCompare(b[1], "pt-BR", { numeric: true }));

  const id = `filtro-${filtro.id}`;
  const entrada = el("input", { id, autocomplete: "off", placeholder: "Digite para buscar" });
  const sugestoes = el("ul", { class: "sugestoes", hidden: "" });
  const marcados = el("div", { class: "marcados" });

  const desenharMarcados = () => {
    marcados.replaceChildren(
      ...[...escolhas[filtro.id]].map((valor) => {
        const botao = el("button", { type: "button", title: "Remover" }, `${opcoes.get(valor)} ×`);
        botao.addEventListener("click", () => {
          escolhas[filtro.id].delete(valor);
          desenharMarcados();
        });
        return botao;
      }),
    );
  };
  const escolher = (valores) => {
    valores.forEach((valor) => escolhas[filtro.id].add(valor));
    entrada.value = "";
    sugestoes.hidden = true;
    desenharMarcados();
  };
  const sugerir = () => {
    const busca = simples(entrada.value.trim());
    const achados = lista
      .filter(([valor, rotulo]) => !escolhas[filtro.id].has(valor) && simples(rotulo).includes(busca))
      .slice(0, MAX_SUGESTOES);
    sugestoes.replaceChildren(
      ...achados.map(([valor, rotulo]) => {
        const botao = el("button", { type: "button" }, rotulo);
        botao.addEventListener("click", () => {
          escolher([valor]);
          entrada.focus();
        });
        return el("li", {}, botao);
      }),
    );
    sugestoes.hidden = !achados.length;
  };

  entrada.addEventListener("input", sugerir);
  // Vários códigos colados de uma vez (separados por espaço, vírgula ou linha).
  entrada.addEventListener("paste", (evento) => {
    const partes = evento.clipboardData.getData("text").split(/[\s,;]+/).filter(Boolean);
    if (!filtro.rotulo || partes.length < 2) return;
    evento.preventDefault();
    escolher(partes.filter((parte) => opcoes.has(parte)));
    const estranhos = partes.filter((parte) => !opcoes.has(parte));
    $("#mensagem").textContent = estranhos.length
      ? `${filtro.nome} não localizado no cadastro: ${estranhos.join(", ")}.`
      : "";
  });
  entrada.addEventListener("focus", sugerir);
  entrada.addEventListener("keydown", (evento) => {
    if (evento.key === "Escape") sugestoes.hidden = true;
    if (evento.key !== "Enter" || !entrada.value.trim()) return;
    evento.preventDefault();
    sugestoes.querySelector("button")?.click();
  });

  const caixa = el("div", { class: "filtro" }, el("label", { for: id }, filtro.nome), entrada, sugestoes, marcados);
  caixa.addEventListener("focusout", (evento) => {
    if (!caixa.contains(evento.relatedTarget)) sugestoes.hidden = true;
  });
  return caixa;
}

$("#limpar").addEventListener("click", () => {
  Object.values(escolhas).forEach((escolha) => escolha.clear());
  $("#resultado").hidden = true;
  $("#nao-localizados").hidden = true;
  prepararFiltros();
});

// ---------- Busca ----------
$("#filtros").addEventListener("submit", async (evento) => {
  evento.preventDefault();
  const mensagem = $("#mensagem");
  const [inicio, fim] = [$("#inicio").value, $("#fim").value];
  $("#resultado").hidden = true;
  $("#nao-localizados").hidden = true;

  const esquecido = FILTROS.find((f) => $(`#filtro-${f.id}`).value.trim());
  if (esquecido) {
    mensagem.textContent = `${esquecido.nome}: escolha um item da lista ou apague "${$(`#filtro-${esquecido.id}`).value.trim()}", que não foi localizado.`;
    return;
  }
  if (inicio > fim) {
    mensagem.textContent = "A data de início é maior que a data final.";
    return;
  }
  if (!Object.values(escolhas).some((escolha) => escolha.size)) {
    mensagem.textContent = "Escolha pelo menos um filtro além das datas.";
    return;
  }

  const botao = $("#filtros button:not([type])");
  botao.disabled = true;
  try {
    const copia = Object.fromEntries(Object.entries(escolhas).map(([id, valores]) => [id, new Set(valores)]));
    const { carregados, faltando } = diasDoPeriodo(catalogo.dias, inicio, fim);
    const caminhos = carregados.flatMap((dia) => catalogo.dias[dia].map((gc) => `vendas/${dia}/${gc}.bin`));
    const todas = await abrirTodos(conexao, caminhos, (prontos, total) => {
      mensagem.textContent = `Lendo as vendas: ${prontos} de ${total} arquivos.`;
    });
    // Guarda só as linhas dos clientes pedidos: trocar de aba fica instantâneo.
    const linhas = todas.filter(([cliente]) => atende(catalogo.clientes.get(cliente), "cliente", copia));
    consulta = { linhas, escolhas: copia, inicio, fim, faltando };
    mensagem.textContent = "";
    // Quem buscou por PV recebe uma folha por PV; nos outros casos, uma por key account.
    folhaPor = copia.pv.size ? "pv" : "ka";
    $("#resultado").hidden = false;
    desenhar();
  } catch (erro) {
    mensagem.textContent = `Não consegui gerar o relatório: ${erro.message}`;
  } finally {
    botao.disabled = false;
  }
});

// ---------- Abas ----------
$("#abas").addEventListener("click", (evento) => {
  const aba = evento.target.closest("[data-status]");
  if (!aba) return;
  status = aba.dataset.status;
  desenhar();
});
$("#folha-por").addEventListener("change", (evento) => {
  folhaPor = evento.target.value;
  desenhar();
});
$("#imprimir").addEventListener("click", () => window.print());

// ---------- Relatório ----------
function desenhar() {
  for (const aba of document.querySelectorAll("#abas [data-status]")) {
    aba.setAttribute("aria-selected", aba.dataset.status === status);
  }
  $("#folha-por").value = folhaPor;
  const pedido = [consulta.linhas, catalogo, consulta.escolhas, status];
  const geral = montar(...pedido);
  const folhas = montarFolhas(...pedido, folhaPor);
  mostrarNaoLocalizados(geral, folhas);
  $("#quantas-folhas").textContent =
    folhas.length > MAX_FOLHAS
      ? `Mostrando as primeiras ${MAX_FOLHAS} de ${numero(folhas.length, 0)} análises. Filtre por key account ou PV para ver as outras.`
      : `${folhas.length} ${folhas.length === 1 ? "análise" : "análises"}`;
  $("#relatorio").replaceChildren(...folhas.slice(0, MAX_FOLHAS).map(desenharFolha));
  // Sem nenhuma venda não há folha para imprimir: fica só a mensagem dos filtros.
  $("#relatorio").hidden = $("#imprimir").hidden = !folhas.length;
}

function desenharFolha(r) {
  const medidas = ([caixas, volume, unidades]) => [numero(caixas, 0), numero(volume, 2), numero(unidades, 0)];
  const periodo = [dataBR(consulta.inicio), dataBR(consulta.fim)];

  return el("article", { class: "folha" },
    el("header", {}, el("div", { class: "topo" },
      el("div", { class: "marcas" },
        el("img", { src: "img/coca-bandeirantes.png", alt: "Coca-Cola Bandeirantes" }),
        el("img", { src: "img/im.png", alt: "Inteligência de Mercado", class: "im" })),
      el("h1", {}, "ANÁLISE PARA CONTRATO"),
      el("img", { src: "img/grupo-jose-alves.png", alt: "Grupo José Alves" }))),
    el("div", { class: "corpo" },
      ...avisos(r),
      el("table", { class: "status" },
        el("tbody", {}, el("tr", {}, el("td", {}, "STATUS NOTA FISCAL:"), el("td", {}, NOME_DO_STATUS[status])))),
      tabela("clientes", [34, 34, 18, 14], ["Cod. Cliente", "Nome Fantasia", "Segmento", "Rota"],
        r.clientes.slice(0, MAX_CLIENTES_NA_TELA).map((c) => [c.codigo, maiusculo(c.nome), maiusculo(c.segmento), c.rota])),
      tabela("contas", [25, 25, 25, 25], ["G.C.", "Key Account", "DATA INICIO VENDA", "DATA FIM VENDA"],
        r.contas.slice(0, MAX_CLIENTES_NA_TELA).map((c) => [maiusculo(c.gc), maiusculo(c.keyAccount), ...periodo])),
      tabela("produtos", LARGURAS_COM_MEDIDAS,
        ["Cód. Produto", "Produto", "VOLUME CX FÍSICA", "TOTAL UN ou LT ou HL", "QDTE. UNIDADE"],
        r.produtos.map((p) => [p.item.codigo, maiusculo(p.item.nome), ...medidas(p.medidas)])),
      tabela("especies", [LARGURAS_COM_MEDIDAS[0] + LARGURAS_COM_MEDIDAS[1], ...LARGURAS_COM_MEDIDAS.slice(2)],
        ["ESPÉCIE", "TOTAL VOLUME CX. FÍSICA", "TOTAL UN ou LT ou HL", "TOTAL QDTE. UNIDADE"],
        r.especies.map((e) => [e.item, ...medidas(e.medidas)])),
      el("footer", {},
        el("span", {}, `DATA DA ÚLTIMA ATUALIZAÇÃO: ${dataBR(conexao.indice.atualizado_em.slice(0, 10))}`),
        el("span", {}, "VERSÃO: 0.8"))),
  );
}

// Fica junto dos filtros, fora da folha impressa.
function mostrarNaoLocalizados(r, folhas) {
  const frases = naoLocalizados(r, folhas, catalogo, consulta.escolhas);
  if (r.semDescricao.length) frases.push(`Produto vendido sem descrição no cadastro: ${r.semDescricao.join(", ")}.`);
  const quadro = $("#nao-localizados");
  quadro.hidden = !frases.length && r.produtos.length > 0;
  const titulo = r.produtos.length ? "Parte da busca não teve venda" : "Venda não localizada";
  const onde = `${NOME_DO_STATUS[status].toLowerCase()}, de ${dataBR(consulta.inicio)} a ${dataBR(consulta.fim)}`;
  quadro.replaceChildren(
    el("strong", {}, `${titulo} (${onde})`),
    el("ul", {}, ...frases.map((frase) => el("li", {}, frase))),
  );
}

// O que quem lê a folha precisa saber para não interpretar errado os totais.
function avisos(r) {
  const textos = [];
  if (conexao.indice.ficticio) textos.push("DADOS FICTÍCIOS: não use este relatório em contrato.");

  const { faltando } = consulta;
  if (faltando.length) {
    const amostra = faltando.slice(0, 10).map(dataBR).join(", ");
    textos.push(`${faltando.length} dia(s) do período sem dados carregados: ${amostra}${faltando.length > 10 ? "…" : ""}`);
  }
  if (r.clientes.length > MAX_CLIENTES_NA_TELA) {
    textos.push(`Lista com os primeiros ${MAX_CLIENTES_NA_TELA} de ${numero(r.clientes.length, 0)} clientes. Os totais consideram todos.`);
  }
  if (r.gerenciasFora.length) {
    textos.push(`Totais só da gerência filtrada. Este key account também tem PVs em: ${r.gerenciasFora.map(maiusculo).join(", ")}`);
  }
  const deProduto = FILTROS.filter((f) => f.de === "produto" && consulta.escolhas[f.id].size)
    .map((f) => `${f.nome}: ${[...consulta.escolhas[f.id]].join(", ")}`);
  if (deProduto.length) textos.push(`Totais só dos produtos filtrados. ${deProduto.join("; ")}`);

  return textos.length ? [el("ul", { class: "avisos" }, ...textos.map((texto) => el("li", {}, texto)))] : [];
}

function tabela(classe, larguras, titulos, linhas) {
  return el("table", { class: classe },
    el("colgroup", {}, ...larguras.map((largura) => el("col", { style: `width:${largura}%` }))),
    el("thead", {}, el("tr", {}, ...titulos.map((titulo) => el("th", {}, titulo)))),
    el("tbody", {}, ...linhas.map((linha) => el("tr", {}, ...linha.map((valor) => el("td", {}, valor))))),
  );
}
