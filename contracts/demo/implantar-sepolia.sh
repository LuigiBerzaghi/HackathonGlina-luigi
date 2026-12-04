#!/usr/bin/env bash
# Deploy real na Sepolia, nunca na mainnet. Carteira exclusiva de teste.
set -euo pipefail
shopt -s inherit_errexit
cd "$(dirname "$0")/.."
: "${SEPOLIA_RPC_URL:?Configure SEPOLIA_RPC_URL}"
: "${ANCORA_PRIVATE_KEY:?Configure ANCORA_PRIVATE_KEY (somente teste)}"
for cmd in forge cast jq; do command -v "$cmd" >/dev/null || { echo "Instale $cmd"; exit 1; }; done
[[ "$(cast chain-id --rpc-url "$SEPOLIA_RPC_URL")" == 11155111 ]] || { echo "Rede incorreta: somente Sepolia."; exit 1; }
GESTOR=$(cast wallet address --private-key "$ANCORA_PRIVATE_KEY")
[[ "$(cast balance "$GESTOR" --rpc-url "$SEPOLIA_RPC_URL")" != 0 ]] || { echo "Carteira sem ETH de teste. Use um faucet Sepolia."; exit 1; }
OUT="demo/sepolia-implantacao.md"
[[ ! -e "$OUT" ]] || { echo "Já existe um relatório; arquive-o antes de novo deploy."; exit 1; }
printf "# Implantação Sepolia — Meu Cartório\n\nChain ID: 11155111. Carteira de teste: %s\n\n| Contrato | Endereço | Transação de implantação |\n|---|---|---|\n" "$GESTOR" > "$OUT"
confirmar() {
  local receipt
  receipt=$(cast receipt --rpc-url "$SEPOLIA_RPC_URL" --json "$1")
  jq -e '(.status == "0x1" or .status == 1 or .status == "1")' <<< "$receipt" >/dev/null
}
implantar() {
  local nome=$1 json endereco tx; shift
  local args=()
  if (( $# )); then args=(--constructor-args "$@"); fi
  json=$(forge create "src/$nome.sol:$nome" --rpc-url "$SEPOLIA_RPC_URL" --private-key "$ANCORA_PRIVATE_KEY" --broadcast --json "${args[@]}")
  endereco=$(jq -er '.deployedTo // .address' <<< "$json")
  tx=$(jq -er '.transactionHash // .tx_hash' <<< "$json")
  [[ "$endereco" =~ ^0x[0-9a-fA-F]{40}$ && "$tx" =~ ^0x[0-9a-fA-F]{64}$ ]] || return 1
  confirmar "$tx" || return 1
  local codigo
  codigo=$(cast code "$endereco" --rpc-url "$SEPOLIA_RPC_URL") || return 1
  [[ "$codigo" =~ ^0x([0-9a-fA-F]{2})+$ ]] || return 1
  printf "| %s | [%s](https://sepolia.etherscan.io/address/%s) | [Transação](https://sepolia.etherscan.io/tx/%s) |\n" "$nome" "$endereco" "$endereco" "$tx" >> "$OUT"
  printf "%s\n" "$endereco"
}
REGISTRO=$(implantar RegistroCarteiras "$GESTOR")
COTA=$(implantar CotaLina "$REGISTRO" "$GESTOR")
DOLAR=$(implantar DolarTeste "$REGISTRO" "$GESTOR")
MERCADO=$(implantar MercadoSecundario "$REGISTRO" "$COTA" "$DOLAR" "$GESTOR" "$GESTOR")
ANCORA=$(implantar AncoraAuditoria)
printf "\nANCORA_CONTRATO: \x60%s\x60\n\n## Configuração e teste de ancoragem\n\n" "$ANCORA" >> "$OUT"
send() {
  local desc=$1 alvo=$2 sig=$3 json tx; shift 3
  json=$(cast send --rpc-url "$SEPOLIA_RPC_URL" --private-key "$ANCORA_PRIVATE_KEY" --json "$alvo" "$sig" "$@")
  tx=$(jq -er '.transactionHash' <<< "$json")
  [[ "$tx" =~ ^0x[0-9a-fA-F]{64}$ ]]
  confirmar "$tx"
  if [[ "$sig" == "ancorar(bytes32,string)" ]]; then
    local topico dados
    topico=$(cast keccak 'Ancorado(bytes32,string)')
    dados=$(cast abi-encode 'evento(string)' "$2")
    cast receipt --rpc-url "$SEPOLIA_RPC_URL" --json "$tx" |
      jq -e --arg alvo "$alvo" --arg topico "$topico" --arg hash "$1" --arg dados "$dados" \
        'any(.logs[]; (.address | ascii_downcase) == ($alvo | ascii_downcase)
          and .topics == [$topico, $hash] and .data == $dados)' >/dev/null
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
if [[ -n "${GITHUB_STEP_SUMMARY:-}" ]]; then
  cat "$OUT" >> "$GITHUB_STEP_SUMMARY"
fi
