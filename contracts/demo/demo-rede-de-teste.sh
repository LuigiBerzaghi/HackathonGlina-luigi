#!/usr/bin/env bash
# Demo do mercado secundário na rede de TESTE (Sepolia ou um anvil local). Tudo é FICTÍCIO.
#
# Implanta os 4 contratos, conta a história da Sofia na rede e deixa no explorador operações
# APROVADAS e BLOQUEADAS (as bloqueadas são enviadas com gás fixo para ficarem registradas como "Fail",
# com o motivo em português no revert).
#
# Funciona no Linux, no Mac e no Windows pelo Git Bash (vem com o Git for Windows).
# Uso:
#   export RPC_URL="https://..."            # nó da Sepolia (ou http://127.0.0.1:8545 para o anvil)
#   export CHAVE_GESTOR="0x..."             # carteira SÓ DE TESTE com ETH de faucet (nunca no repositório)
#   bash demo/demo-rede-de-teste.sh
#
# A chave do gestor faz os papéis da estrutura (gestor, emissor, cartório, oráculo) e paga o gás das
# outras carteiras da demo (António, Sofia, Inês, Otto), cujas chaves são derivadas da dela.
set -euo pipefail
cd "$(dirname "$0")/.."

: "${RPC_URL:?defina RPC_URL}"
: "${CHAVE_GESTOR:?defina CHAVE_GESTOR}"
VALOR_GAS="${VALOR_GAS:-0.004ether}"   # ETH de teste enviado a cada carteira da demo para pagar o gás
GAS_BLOQUEADA="${GAS_BLOQUEADA:-300000}"
FORGE_ARGS="${FORGE_ARGS:-}"            # ex.: --use /caminho/solc --offline

CHAIN_ID=$(cast chain-id --rpc-url "$RPC_URL")
case "$CHAIN_ID" in
  11155111) EXPLORADOR="https://sepolia.etherscan.io/tx/" ;;
  31337) EXPLORADOR="(anvil local) " ;;
  *) echo "Rede $CHAIN_ID não é de teste conhecida (Sepolia 11155111 ou anvil 31337). Parando."; exit 1 ;;
esac

# extrai o hash da transação do JSON do cast, sem depender do jq (que não vem no Windows/Git Bash)
hash_da_tx() { grep -o '"transactionHash": *"0x[0-9a-fA-F]*"' | grep -o '0x[0-9a-fA-F]*' | head -1; }
chave() { cast keccak "lina-demo:$1:$CHAVE_GESTOR"; }
endereco() { cast wallet address --private-key "$1"; }

GESTOR=$(endereco "$CHAVE_GESTOR")
K_ANTONIO=$(chave antonio); ANTONIO=$(endereco "$K_ANTONIO")
K_SOFIA=$(chave sofia);     SOFIA=$(endereco "$K_SOFIA")
K_INES=$(chave ines);       INES=$(endereco "$K_INES")
K_OTTO=$(chave otto);       OTTO=$(endereco "$K_OTTO")

RELATORIO="demo/ultima-demo.md"
{
  echo "# Última demo na rede de teste (chainId $CHAIN_ID)"
  echo
  echo "| # | Operação | Resultado | Transação |"
  echo "|---|---|---|---|"
} > "$RELATORIO"
N=0

registrar() { # $1 operação, $2 resultado, $3 hash
  N=$((N + 1))
  echo "| $N | $1 | $2 | ${EXPLORADOR}$3 |" >> "$RELATORIO"
  printf '%-3s %-70s %s\n' "$N" "$1" "$2"
}

implantar() { # $1 contrato, demais = argumentos do construtor
  local alvo=$1; shift
  local saida
  # shellcheck disable=SC2086
  saida=$(forge create $FORGE_ARGS "src/$alvo.sol:$alvo" --rpc-url "$RPC_URL" --private-key "$CHAVE_GESTOR" \
    --broadcast ${1:+--constructor-args "$@"} 2>&1)
  echo "$saida" | awk '/Deployed to:/ {print $3}'
}

ok() { # $1 descrição, $2 chave, $3 contrato, $4 assinatura, demais = argumentos
  local desc=$1 k=$2 alvo=$3 sig=$4; shift 4
  local tx
  tx=$(cast send --rpc-url "$RPC_URL" --private-key "$k" --json "$alvo" "$sig" "$@" | hash_da_tx)
  registrar "$desc" "✅ aprovada" "$tx"
}

bloqueada() { # igual a ok(), mas espera o bloqueio: envia com gás fixo e mostra o motivo
  local desc=$1 k=$2 alvo=$3 sig=$4; shift 4
  local motivo tx status
  local dados
  dados=$(cast call --rpc-url "$RPC_URL" --from "$(endereco "$k")" "$alvo" "$sig" "$@" 2>&1 \
    | grep -o 'data: "0x[0-9a-fA-F]*"' | grep -o '0x[0-9a-fA-F]*' | head -1 || true)
  motivo=$(cast decode-error --sig "Bloqueado(uint8,string)" "$dados" 2>/dev/null | paste -sd ' ' | sed 's/"//g' || true)
  [ -n "$motivo" ] && motivo="código $motivo"
  tx=$(cast send --rpc-url "$RPC_URL" --private-key "$k" --gas-limit "$GAS_BLOQUEADA" --json "$alvo" "$sig" "$@" 2>/dev/null \
    | hash_da_tx || true)
  status=$(cast receipt --rpc-url "$RPC_URL" "$tx" status 2>/dev/null || echo "?")
  if [ "$status" = "1" ] || [ "$status" = "1 (success)" ]; then
    echo "ERRO: '$desc' deveria ter sido bloqueada"; exit 1
  fi
  registrar "$desc" "⛔ bloqueada: ${motivo:-ver revert no explorador}" "$tx"
}

echo "== Implantando (gestor $GESTOR)"
REGISTRO=$(implantar RegistroCarteiras "$GESTOR")
COTA=$(implantar CotaLina "$REGISTRO" "$GESTOR")
DOLAR=$(implantar DolarTeste "$REGISTRO" "$GESTOR")
MERCADO=$(implantar MercadoSecundario "$REGISTRO" "$COTA" "$DOLAR" "$GESTOR" "$GESTOR")
{
  echo
  echo "Contratos: RegistroCarteiras \`$REGISTRO\` · CotaLina \`$COTA\` · DolarTeste \`$DOLAR\` · MercadoSecundario \`$MERCADO\`"
  echo
} >> "$RELATORIO"
echo "RegistroCarteiras $REGISTRO"; echo "CotaLina $COTA"; echo "DolarTeste $DOLAR"; echo "MercadoSecundario $MERCADO"

echo "== Papéis e gás das carteiras da demo"
send() { cast send --rpc-url "$RPC_URL" --private-key "$CHAVE_GESTOR" "$@" > /dev/null; }
send "$COTA" "grantRole(bytes32,address)" "$(cast keccak EMISSOR_ROLE)" "$GESTOR"
send "$COTA" "grantRole(bytes32,address)" "$(cast keccak CARTORIO_ROLE)" "$GESTOR"
send "$COTA" "grantRole(bytes32,address)" "$(cast keccak MERCADO_ROLE)" "$MERCADO"
send "$MERCADO" "grantRole(bytes32,address)" "$(cast keccak CARTORIO_ROLE)" "$GESTOR"
send "$MERCADO" "grantRole(bytes32,address)" "$(cast keccak ORACULO_ROLE)" "$GESTOR"
for a in "$ANTONIO" "$SOFIA" "$INES" "$OTTO"; do send --value "$VALOR_GAS" "$a"; done

echo "== A história (as linhas também vão para $RELATORIO)"
AGORA=$(cast block latest -f timestamp --rpc-url "$RPC_URL")
CARENCIA=$((AGORA + 450 * 86400))   # faltam 15 de 24 meses: penalidade de saída antecipada ≈ 5 %
ok "Gestor aprova as carteiras do António, da Inês e da tesouraria (só sim/não)" "$CHAVE_GESTOR" "$REGISTRO" \
  "aprovarVarias(address[])" "[$ANTONIO,$INES,$GESTOR]"
bloqueada "Emitir 5.000 cotas para o António antes de existirem as demais (seria 100 % do total)" "$CHAVE_GESTOR" "$COTA" \
  "emitir(address,uint256,uint64)" "$ANTONIO" 5000 "$CARENCIA"
ok "Gestor isenta a tesouraria do limite de concentração" "$CHAVE_GESTOR" "$COTA" "definirIsencao(address,bool)" "$GESTOR" true
ok "Estrutura emite 95.000 cotas dos demais cotistas (tesouraria)" "$CHAVE_GESTOR" "$COTA" \
  "emitir(address,uint256,uint64)" "$GESTOR" 95000 0
ok "Estrutura emite 5.000 cotas para o António (carência até +450 dias)" "$CHAVE_GESTOR" "$COTA" \
  "emitir(address,uint256,uint64)" "$ANTONIO" 5000 "$CARENCIA"
ok "Torneira: US\$ 100.000,00 de teste para a Inês" "$CHAVE_GESTOR" "$DOLAR" "emitir(address,uint256)" "$INES" 10000000
ok "Oráculo publica a cotação de tela: US\$ 10,00" "$CHAVE_GESTOR" "$MERCADO" "publicarCotacao(uint256)" 1000
bloqueada "Inês tenta passar cotas ao Otto, que não tem cadastro" "$K_INES" "$COTA" "transfer(address,uint256)" "$OTTO" 1
ok "Cartório registra o evento: carteira do António bloqueada" "$CHAVE_GESTOR" "$COTA" "abrirSucessao(address)" "$ANTONIO"
bloqueada "António (carteira em sucessão) tenta vender por fora" "$K_ANTONIO" "$COTA" "transfer(address,uint256)" "$INES" 100
REF=$(cast keccak "demo:quinhao:sofia")
bloqueada "Cartório tenta ofertar o quinhão antes de a Sofia ser verificada" "$CHAVE_GESTOR" "$MERCADO" \
  "ofertarPorSucessao(address,address,uint256,bytes32)" "$ANTONIO" "$SOFIA" 3000 "$REF"
ok "Sofia passa na verificação (fora da rede); gestor aprova a carteira dela" "$CHAVE_GESTOR" "$REGISTRO" "aprovar(address)" "$SOFIA"
ok "Cartório põe à venda o quinhão da Sofia (3.000 cotas, dinheiro para ela)" "$CHAVE_GESTOR" "$MERCADO" \
  "ofertarPorSucessao(address,address,uint256,bytes32)" "$ANTONIO" "$SOFIA" 3000 "$REF"
OFERTA=$(cast call --rpc-url "$RPC_URL" "$MERCADO" "totalOfertas()(uint256)")
bloqueada "Otto (sem cadastro) tenta propor" "$K_OTTO" "$MERCADO" "propor(uint256,uint256)" "$OFERTA" 975
bloqueada "Inês propõe US\$ 9,49 (abaixo do piso: valor de resgate)" "$K_INES" "$MERCADO" "propor(uint256,uint256)" "$OFERTA" 949
bloqueada "Inês propõe US\$ 10,01 (acima da cotação de tela)" "$K_INES" "$MERCADO" "propor(uint256,uint256)" "$OFERTA" 1001
ok "Inês propõe US\$ 9,75 por cota (meio da faixa)" "$K_INES" "$MERCADO" "propor(uint256,uint256)" "$OFERTA" 975
PROPOSTA=$(cast call --rpc-url "$RPC_URL" "$MERCADO" "totalPropostas()(uint256)")
ok "Sofia aceita a proposta" "$K_SOFIA" "$MERCADO" "aceitar(uint256)" "$PROPOSTA"
ok "Inês autoriza o mercado a debitar US\$ 29.250,00" "$K_INES" "$DOLAR" "approve(address,uint256)" "$MERCADO" 2925000
bloqueada "Inês tenta liquidar sozinha (só o cartório liquida a sucessão)" "$K_INES" "$MERCADO" "liquidar(uint256)" "$PROPOSTA"
ok "Cartório executa o quinhão: liquidação" "$CHAVE_GESTOR" "$MERCADO" "liquidar(uint256)" "$PROPOSTA"
bloqueada "Cartório tenta liquidar de novo (nenhuma execução duplicada)" "$CHAVE_GESTOR" "$MERCADO" "liquidar(uint256)" "$PROPOSTA"

# Saldo do DolarTeste vem em centavos (2 casas, como no contrato); só formata para exibir.
fmt_usd() {
  local c=$1 inteiro
  inteiro=$(echo $((c / 100)) | sed -E ':a;s/^([0-9]+)([0-9]{3})/\1.\2/;ta')
  printf 'US$ %s,%02d' "$inteiro" $((c % 100))
}

SALDO_SOFIA=$(cast call --rpc-url "$RPC_URL" "$DOLAR" "balanceOf(address)(uint256)" "$SOFIA" | awk '{print $1}')
COTAS_INES=$(cast call --rpc-url "$RPC_URL" "$COTA" "balanceOf(address)(uint256)" "$INES" | awk '{print $1}')
{
  echo
  echo "Resultado: Sofia recebeu $(fmt_usd "$SALDO_SOFIA") em dólar de teste; Inês ficou com ${COTAS_INES} cotas."
} >> "$RELATORIO"
echo "Sofia recebeu $(fmt_usd "$SALDO_SOFIA"); Inês tem $COTAS_INES cotas."
echo "Relatório: contracts/$RELATORIO"
