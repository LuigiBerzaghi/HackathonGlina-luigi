# Âncora da trilha na rede de teste (Sepolia)

O contrato `AncoraAuditoria` recebe o último hash da trilha de auditoria de um sandbox e emite o evento `Ancorado(bytes32 hash, string sandbox)`. Ele não guarda nada e não move valor: só deixa um registro público, com data, de que aquela trilha existia daquele jeito. Se alguém adulterar a trilha depois, o hash recalculado (`GET /api/auditoria/verificar`) deixa de bater com o hash ancorado.

Tudo é FICTÍCIO e só roda em **rede de teste**. O backend recusa assinar se o nó RPC não for da Sepolia (chainId 11155111). Nenhum dado pessoal vai para a rede: o hash é SHA-256 e o sandbox é um UUID aleatório.

## Testar (Foundry)

```bash
curl -L https://foundry.paradigm.xyz | bash && foundryup   # instala o forge
cd contracts
forge test -vv
```

Os testes (`test/AncoraAuditoria.t.sol`) não dependem de bibliotecas externas. Eles cobrem:
- o dono é quem implantou;
- o dono ancora e o evento sai com o hash e o sandbox;
- outra conta é recusada (`SomenteDono`);
- hash vazio é recusado (`HashVazio`);
- fuzz: qualquer hash não vazio é aceito.

## Implantar na Sepolia (uma vez)

Use uma carteira **só de teste**, com ETH de faucet da Sepolia. Nunca coloque a chave em arquivo do repositório.

```bash
export SEPOLIA_RPC_URL="https://..."          # URL do seu provedor RPC da Sepolia
export ANCORA_PRIVATE_KEY="0x..."             # chave da carteira de teste (só no seu terminal)
forge create src/AncoraAuditoria.sol:AncoraAuditoria \
  --rpc-url "$SEPOLIA_RPC_URL" --private-key "$ANCORA_PRIVATE_KEY" --broadcast
```

O comando mostra `Deployed to: 0x...`. Esse é o `ANCORA_CONTRATO`.

## Ligar no backend

No painel do Render (**Environment**), ou no seu terminal para rodar localmente, defina as três variáveis: `SEPOLIA_RPC_URL`, `ANCORA_PRIVATE_KEY` (a mesma conta que implantou, porque só o dono ancora) e `ANCORA_CONTRATO`.

- `GET /api/auditoria/ancora` mostra se a âncora está ativa e as ancoragens do sandbox.
- `POST /api/auditoria/ancorar` (persona `auditoria` ou analista) publica o último hash e devolve o link do Etherscan da Sepolia.
- Sem as variáveis, as duas rotas respondem "âncora desativada" e nada mais muda.

O hash ancorado cobre a trilha até o evento anterior ao registro `ancorar_trilha`, que entra na trilha logo depois.
