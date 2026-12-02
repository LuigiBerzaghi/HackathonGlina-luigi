# Interface de Sucessão — como o cartório se liga a uma cota tokenizada

> Tudo é FICTÍCIO: estrutura, pessoas, carteiras e jurisdições. Só rede de teste.

O desafio D-6 pede que a portabilidade e o resgate estejam **ligados** ao mercado de cotas tokenizadas do D-9. Essa ligação não exige um mercado inteiro. Ela cabe em **quatro chamadas** do cartório para a cota:

| # | Momento no cartório | O que acontece na cota | No backend | No contrato | Equivalente no ERC-3643 |
|---|---|---|---|---|---|
| 1 | Identidade do herdeiro verificada (`POST /api/quinhoes/{id}/identidade`) | A carteira dele entra na lista de aprovados (um endereço com um sim ou um não) | `mercado.aprovar_por_identidade` | `RegistroCarteiras.aprovar` | Registro de identidades (`isVerified`) |
| 2 | Falecimento comunicado (`POST /api/eventos`) | A carteira do titular para de se mover sozinha | `mercado.bloquear_para_sucessao` | `ISucessao.abrirSucessao` | Congelar o endereço (`setAddressFrozen`) |
| 3 | Execução do quinhão (`POST /api/quinhoes/{id}/executar`), só depois do parecer e do prazo | As cotas do quinhão vão para o destino aprovado, ou são queimadas no resgate. A referência do quinhão (um hash) só vale uma vez | `mercado.executar_saida` | `ISucessao.transferirPorSucessao` / `resgatarPorSucessao` | Transferência forçada (`forcedTransfer`) / queima (`burn`) |
| 4 | Prova de vida ou arquivamento (`POST /api/titular/prova-de-vida`, `POST /api/casos/{id}/arquivamento`) | A carteira do titular volta ao normal | `mercado.encerrar_sucessao` | `ISucessao.encerrarSucessao` | Descongelar o endereço |

No `/docs` da API, essas rotas aparecem também no grupo **"interface de sucessão"**.

## O contrato: `contracts/src/ISucessao.sol`

```solidity
interface ISucessao {
    function abrirSucessao(address titular) external;
    function encerrarSucessao(address titular) external;
    function transferirPorSucessao(address titular, address destino, uint256 quantidade, bytes32 referencia) external;
    function resgatarPorSucessao(address titular, uint256 quantidade, bytes32 referencia) external;
    function emSucessao(address titular) external view returns (bool);
}
```

- **Qualquer cota permissionada que implemente essa interface pode ser ligada ao cartório.** A aprovação do herdeiro (chamada 1) fica na lista de aprovados, fora da cota, como no ERC-3643.
- A **`CotaLina` é a implementação de referência.** Ela anuncia a interface pelo ERC-165 (`supportsInterface(type(ISucessao).interfaceId)`), e o cartório pode conferir isso antes de ligar uma cota nova.
- A interface **não abre atalho de permissão.** Só quem tem o papel de cartório (`CARTORIO_ROLE`) chama as funções. A gestora da lista não executa sucessão, e o cartório não mexe na lista.
- `contracts/test/InterfaceSucessao.t.sol` executa uma sucessão inteira chamando **só a interface**:
  - aprova a herdeira, abre a sucessão, transfere, resgata e encerra;
  - confere os eventos;
  - confere o ERC-165;
  - confere que ninguém sem o papel de cartório usa a interface.

## E o mercado secundário?

A **venda no mercado secundário** (oferta → proposta → aceite → liquidação, regra de preço com piso, teto e spread) é **um uso a mais** dessa ligação, não um requisito dela. O cartório oferta o quinhão a partir da carteira bloqueada do titular, quem compra propõe, o beneficiário aceita, e a execução do quinhão liquida. Os detalhes estão em [`mercado-secundario.md`](mercado-secundario.md).

**Nenhum recurso novo de D-9 entrou aqui.** A interface só dá nome e contrato às chamadas que o cartório já fazia.

## Privacidade

Pela interface só passam endereços, quantidades e a referência do quinhão (um hash). Nome, país, documento e parecer ficam no cartório, fora da rede. Na rede, uma carteira aprovada é só um endereço com um sim ou um não.
