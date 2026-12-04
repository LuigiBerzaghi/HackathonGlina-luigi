#!/usr/bin/env bash
# Deploy real na Sepolia, nunca na mainnet. Carteira exclusiva de teste.
#
# Ordem: AncoraAuditoria PRIMEIRO. É o único contrato que a API usa (ANCORA_CONTRATO no Render),
# então o endereço dele fica salvo no relatório e no resumo da execução mesmo que um passo
# posterior falhe. Toda falha imprime o motivo (antes o roteiro saía com código 1 sem dizer nada).
# Leituras na rede são repetidas algumas vezes: RPCs com balanceamento de carga às vezes respondem
# de um nó um bloco atrás (o contrato "ainda não existe" logo depois da confirmação).
set -euo pipefail
shopt -s inherit_errexit
cd "$(dirname "$0")/.."

falha() { echo "ERRO: $*" >&2; exit 1; }
info() { echo "→ $*" >&2; }

: "${SEPOLIA_RPC_URL:?Configure SEPOLIA_RPC_URL}"
: "${ANCORA_PRIVATE_KEY:?Configure ANCORA_PRIVATE_KEY (somente teste)}"
for cmd in forge cast jq; do command -v "$cmd" >/dev/null || falha "Instale $cmd"; done

OUT="demo/sepolia-implantacao.md"
publicar_resumo() {
  # Roda no fim, com sucesso OU falha: o que já foi implantado aparece no resumo da execução.
  if [[ -n "${GITHUB_STEP_SUMMARY:-}" && -f "$OUT" ]]; then cat "$OUT" >> "$GITHUB_STEP_SUMMARY"; fi
}
trap publicar_resumo EXIT

# Repete um comando de leitura (até 10 vezes, 3 s entre elas). Saída do comando no stdout.
tentar() {
  local i saida
  for i in 1 2 3 4 5 6 7 8 9 10; do
    if saida=$("$@" 2>/tmp/tentar.err); then printf "%s" "$saida"; return 0; fi
    sleep 3
  done
  cat /tmp/tentar.err >&2 || true
  return 1
}

CHAIN=$(tentar cast chain-id --rpc-url "$SEPOLIA_RPC_URL") || falha "O RPC não respondeu ao chain-id. Confira SEPOLIA_RPC_URL (precisa ser uma URL da Sepolia)."
[[ "$CHAIN" == 11155111 ]] || falha "Rede incorreta (chain id $CHAIN). Este roteiro só roda na Sepolia (11155111)."
GESTOR=$(cast wallet address --private-key "$ANCORA_PRIVATE_KEY") || falha "ANCORA_PRIVATE_KEY inválida."
SALDO=$(tentar cast balance "$GESTOR" --ether --rpc-url "$SEPOLIA_RPC_URL") || falha "Não consegui ler o saldo da carteira."
info "Carteira de teste: $GESTOR — saldo: $SALDO ETH (Sepolia)"
[[ "$SALDO" != 0 && "$SALDO" != "0.000000000000000000" ]] || falha "Carteira sem ETH de teste. Use um faucet Sepolia."

[[ ! -e "$OUT" ]] || falha "Já existe um relatório; arquive-o antes de novo deploy."
printf "# Implantação Sepolia — Meu Cartório\n\nChain ID: 11155111. Carteira de teste: %s\n\n| Contrato | Endereço | Transação de implantação |\n|---|---|---|\n" "$GESTOR" > "$OUT"

confirmar() {
  local receipt
  receipt=$(tentar cast receipt --rpc-url "$SEPOLIA_RPC_URL" --json "$1") || { echo "ERRO: sem recibo para $1" >&2; return 1; }
  jq -e '(.status == "0x1" or .status == 1 or .status == "1")' <<< "$receipt" >/dev/null \
    || { echo "ERRO: a transação $1 foi revertida na rede (status $(jq -r .status <<< "$receipt"))." >&2; return 1; }
}

codigo_publicado() {
  local codigo
  codigo=$(cast code "$1" --rpc-url "$SEPOLIA_RPC_URL") || return 1
  [[ "$codigo" =~ ^0x([0-9a-fA-F]{2})+$ ]]
}

implantar() {
  local nome=$1 json endereco tx; shift
  local args=()
  if (( $# )); then args=(--constructor-args "$@"); fi
  info "Implantando $nome…"
  json=$(forge create "src/$nome.sol:$nome" --rpc-url "$SEPOLIA_RPC_URL" --private-key "$ANCORA_PRIVATE_KEY" --broadcast --json "${args[@]}") \
    || { echo "ERRO: forge create falhou para $nome." >&2; return 1; }
  # Se o forge misturar avisos com o JSON, fica só com a última linha que é um objeto JSON.
  if ! jq -e . <<< "$json" >/dev/null 2>&1; then json=$(grep -E '^[[:space:]]*\{' <<< "$json" | tail -n 1); fi
  endereco=$(jq -er '.deployedTo // .address' <<< "$json") || { echo "ERRO: $nome sem endereço na saída: $json" >&2; return 1; }
  tx=$(jq -er '.transactionHash // .tx_hash' <<< "$json") || { echo "ERRO: $nome sem transação na saída: $json" >&2; return 1; }
  [[ "$endereco" =~ ^0x[0-9a-fA-F]{40}$ && "$tx" =~ ^0x[0-9a-fA-F]{64}$ ]] || { echo "ERRO: saída inesperada do forge para $nome: $json" >&2; return 1; }
  confirmar "$tx" || return 1
  tentar codigo_publicado "$endereco" >/dev/null || { echo "ERRO: $nome ($endereco) sem bytecode na rede depois de 30 s." >&2; return 1; }
  printf "| %s | [%s](https://sepolia.etherscan.io/address/%s) | [Transação](https://sepolia.etherscan.io/tx/%s) |\n" "$nome" "$endereco" "$endereco" "$tx" >> "$OUT"
  info "$nome: $endereco"
  printf "%s\n" "$endereco"
}

# 1) O contrato da âncora, que é o que a API precisa.
ANCORA=$(implantar AncoraAuditoria) || falha "Implantação do AncoraAuditoria falhou."
printf "\nANCORA_CONTRATO: \x60%s\x60\n\n" "$ANCORA" >> "$OUT"
info "ANCORA_CONTRATO = $ANCORA  (cole este valor no Environment do Render)"
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  printf "## ANCORA_CONTRATO\n\n\x60%s\x60 — [Etherscan](https://sepolia.etherscan.io/address/%s)\n\n" "$ANCORA" "$ANCORA" >> "$GITHUB_STEP_SUMMARY"
fi

# 2) Os contratos do mercado (demonstração on-chain; a API não depende deles).
printf "| Contrato | Endereço | Transação de implantação |\n|---|---|---|\n" >> "$OUT"
REGISTRO=$(implantar RegistroCarteiras "$GESTOR") || falha "Implantação do RegistroCarteiras falhou."
COTA=$(implantar CotaLina "$REGISTRO" "$GESTOR") || falha "Implantação do CotaLina falhou."
DOLAR=$(implantar DolarTeste "$REGISTRO" "$GESTOR") || falha "Implantação do DolarTeste falhou."
MERCADO=$(implantar MercadoSecundario "$REGISTRO" "$COTA" "$DOLAR" "$GESTOR" "$GESTOR") || falha "Implantação do MercadoSecundario falhou."
printf "\n## Configuração e teste de ancoragem\n\n" >> "$OUT"

send() {
  local desc=$1 alvo=$2 sig=$3 json tx; shift 3
  info "$desc…"
  json=$(cast send --rpc-url "$SEPOLIA_RPC_URL" --private-key "$ANCORA_PRIVATE_KEY" --json "$alvo" "$sig" "$@") \
    || falha "cast send falhou em: $desc"
  tx=$(jq -er '.transactionHash' <<< "$json") || falha "Sem hash de transação em: $desc ($json)"
  [[ "$tx" =~ ^0x[0-9a-fA-F]{64}$ ]] || falha "Hash inesperado em: $desc ($tx)"
  confirmar "$tx" || falha "Transação não confirmada em: $desc"
  if [[ "$sig" == "ancorar(bytes32,string)" ]]; then
    local topico dados
    topico=$(cast keccak 'Ancorado(bytes32,string)')
    dados=$(cast abi-encode 'evento(string)' "$2")
    tentar cast receipt --rpc-url "$SEPOLIA_RPC_URL" --json "$tx" |
      jq -e --arg alvo "$alvo" --arg topico "$topico" --arg hash "$1" --arg dados "$dados" \
        'any(.logs[]; (.address | ascii_downcase) == ($alvo | ascii_downcase)
          and (.topics | map(ascii_downcase)) == [$topico, ($hash | ascii_downcase)] and (.data | ascii_downcase) == ($dados | ascii_downcase))' >/dev/null \
      || falha "O evento Ancorado não apareceu como esperado na transação $tx"
  fi
  printf -- "- %s: [transação confirmada](https://sepolia.etherscan.io/tx/%s)\n" "$desc" "$tx" >> "$OUT"
}
send "Papel de emissor" "$COTA" "grantRole(bytes32,address)" "$(cast keccak EMISSOR_ROLE)" "$GESTOR"
send "Papel de cartório" "$COTA" "grantRole(bytes32,address)" "$(cast keccak CARTORIO_ROLE)" "$GESTOR"
send "Papel de mercado" "$COTA" "grantRole(bytes32,address)" "$(cast keccak MERCADO_ROLE)" "$MERCADO"
send "Cartório no mercado" "$MERCADO" "grantRole(bytes32,address)" "$(cast keccak CARTORIO_ROLE)" "$GESTOR"
send "Oráculo no mercado" "$MERCADO" "grantRole(bytes32,address)" "$(cast keccak ORACULO_ROLE)" "$GESTOR"
# Hash sintético e rótulo público, sem dados pessoais nem ID de sandbox real.
HASH=$(printf "Meu Cartorio - prova sintetica Sepolia" | sha256sum | cut -d " " -f1)
send "Ancoragem sintética (não é uma trilha de usuário)" "$ANCORA" "ancorar(bytes32,string)" "0x$HASH" "demo-publica-sepolia"
printf "\nImplantação e configuração concluídas. A demo web continua usando seu espelho local; configure o Render para habilitar a âncora.\n" >> "$OUT"
cat "$OUT"
