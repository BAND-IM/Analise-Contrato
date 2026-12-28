// DADOS: baixa os arquivos da API e abre com a senha.
// É o caminho inverso de gerador/cripto.py.

const API = "api/v1/";
const TAMANHO_IV = 12;
const DOWNLOADS_JUNTOS = 8;

export class SenhaIncorreta extends Error {}

export async function conectar(senha) {
  const resposta = await fetch(API + "index.json", { cache: "no-store" });
  if (!resposta.ok) throw new Error("Os dados ainda não foram gerados.");
  const indice = await resposta.json();
  const chave = await criarChave(senha, indice);

  const abrir = async (caminho, opcoes) => {
    const arquivo = await fetch(API + caminho, opcoes);
    if (!arquivo.ok) throw new Error(`Não consegui baixar ${caminho}.`);
    return destrancar(chave, await arquivo.arrayBuffer());
  };

  const catalogo = await abrir("catalogo.bin", { cache: "no-store" });
  return { indice, catalogo, abrir };
}

async function criarChave(senha, { sal, iteracoes }) {
  const bytes = (texto) => new TextEncoder().encode(texto);
  const base = await crypto.subtle.importKey("raw", bytes(senha), "PBKDF2", false, ["deriveKey"]);
  const salt = Uint8Array.from(sal.match(/../g), (par) => parseInt(par, 16));
  return crypto.subtle.deriveKey(
    { name: "PBKDF2", hash: "SHA-256", salt, iterations: iteracoes },
    base,
    { name: "AES-GCM", length: 256 },
    false,
    ["decrypt"],
  );
}

async function destrancar(chave, dados) {
  const iv = dados.slice(0, TAMANHO_IV);
  let compactado;
  try {
    compactado = await crypto.subtle.decrypt({ name: "AES-GCM", iv }, chave, dados.slice(TAMANHO_IV));
  } catch {
    throw new SenhaIncorreta("Senha incorreta.");
  }
  const fluxo = new Blob([compactado]).stream().pipeThrough(new DecompressionStream("gzip"));
  return new Response(fluxo).json();
}

// Baixa vários arquivos, alguns de cada vez, avisando o andamento.
export async function abrirTodos(conexao, caminhos, aoAvancar) {
  const linhas = [];
  let proximo = 0;
  let prontos = 0;
  const trabalhar = async () => {
    while (proximo < caminhos.length) {
      for (const linha of await conexao.abrir(caminhos[proximo++])) linhas.push(linha);
      aoAvancar(++prontos, caminhos.length);
    }
  };
  await Promise.all(Array.from({ length: DOWNLOADS_JUNTOS }, trabalhar));
  return linhas;
}
