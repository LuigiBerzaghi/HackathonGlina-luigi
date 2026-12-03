# Dependências e licenças

Gerado com [pip-licenses](https://github.com/raimon49/pip-licenses) 5.5.5 (MIT) em 01/12/2026, em ambientes limpos criados só a partir de `requirements.txt` e `requirements-dev.txt`.

**Conferência de copyleft:** `pip-licenses --fail-on="GPL;LGPL;AGPL;MPL;Mozilla;EPL;CDDL;EUPL;SSPL"` passou nos dois ambientes. Nenhuma dependência é GPL, LGPL, AGPL, MPL, EPL, CDDL, EUPL ou SSPL, como exige o edital.

## Produção (o que roda na demo)

| Name              | Version | License                    | URL                                                                                |
|-------------------|---------|----------------------------|------------------------------------------------------------------------------------|
| PyYAML            | 6.0.4   | MIT License                | https://pyyaml.org/                                                                |
| SQLAlchemy        | 2.1.9   | MIT                        | https://www.sqlalchemy.org                                                         |
| annotated-doc     | 0.0.7   | MIT                        | https://github.com/fastapi/annotated-doc                                           |
| annotated-types   | 0.8.0   | MIT                        | https://github.com/annotated-types/annotated-types                                 |
| anyio             | 4.16.0  | MIT                        | https://anyio.readthedocs.io/en/stable/versionhistory.html                         |
| cffi              | 2.1.1   | MIT-0                      | https://cffi.readthedocs.io/en/latest/whatsnew.html                                |
| click             | 8.5.1   | BSD-3-Clause               | https://github.com/pallets/click/                                                  |
| cryptography      | 50.0.2  | Apache-2.0 OR BSD-3-Clause | https://github.com/pyca/cryptography                                               |
| fastapi           | 0.165.0 | MIT                        | https://github.com/fastapi/fastapi                                                 |
| h11               | 0.16.0  | MIT License                | https://github.com/python-hyper/h11                                                |
| idna              | 3.20    | BSD-3-Clause               | https://github.com/kjd/idna                                                        |
| opentelemetry-api | 1.45.3  | Apache-2.0                 | https://github.com/open-telemetry/opentelemetry-python/tree/main/opentelemetry-api |
| pycparser         | 3.12    | BSD-3-Clause               | https://github.com/eliben/pycparser                                                |
| pydantic          | 2.14.4  | MIT                        | https://github.com/pydantic/pydantic                                               |
| pydantic_core     | 2.50.5  | MIT                        | https://github.com/pydantic                                                        |
| starlette         | 1.10.0  | BSD-3-Clause               | https://github.com/Kludex/starlette                                                |
| typing-inspection | 0.4.5   | MIT                        | https://github.com/pydantic/typing-inspection                                      |
| typing_extensions | 4.16.0  | PSF-2.0                    | https://github.com/python/typing_extensions                                        |
| uvicorn           | 0.55.0  | BSD-3-Clause               | https://uvicorn.dev/                                                               |

## Só para testes

| Name              | Version | License                    | URL                                                                                |
|-------------------|---------|----------------------------|------------------------------------------------------------------------------------|
| Pygments          | 2.21.0  | BSD-2-Clause               | https://pygments.org                                                               |
| iniconfig         | 2.3.1   | MIT                        | https://github.com/pytest-dev/iniconfig                                            |
| packaging         | 26.4    | Apache-2.0 OR BSD-2-Clause | https://github.com/pypa/packaging                                                  |
| pluggy            | 1.7.0   | MIT License                | https://github.com/pytest-dev/pluggy                                               |
| pytest            | 9.2.0   | MIT                        | https://docs.pytest.org/en/latest/                                                 |

### Por que não usamos o `httpx`

O `TestClient` do FastAPI exige o `httpx`, e o `httpx` depende do `certifi`, licenciado em **MPL-2.0** (copyleft fraco). Pelo mesmo motivo que evitamos o Hypothesis (também MPL-2.0), trocamos o `TestClient` por `tests/cliente.py`: um cliente ASGI de cerca de 100 linhas, só com a biblioteca padrão, que chama o app em memória.

## Âncora na Sepolia (opcional)

Instaladas por `requirements-ancora.txt`, que é o que o `render.yaml` usa. Sem as variáveis `SEPOLIA_RPC_URL`, `ANCORA_PRIVATE_KEY` e `ANCORA_CONTRATO`, ficam instaladas mas sem uso. O mesmo `--fail-on` passou.

| Name         | Version    | License                    | URL                                      |
|--------------|------------|----------------------------|------------------------------------------|
| bitarray     | 3.12.4     | PSF-2.0                    | https://github.com/ilanschnell/bitarray  |
| ckzg         | 2.1.8      | Apache-2.0                 | https://github.com/ethereum/c-kzg-4844   |
| cytoolz      | 1.2.0      | BSD-3-Clause               | https://github.com/pytoolz/cytoolz       |
| eth-account  | 0.14.0     | MIT                        | https://github.com/ApeWorX/eth-account   |
| eth-hash     | 0.8.0      | MIT License                | https://github.com/ethereum/eth-hash     |
| eth-keyfile  | 0.10.0     | MIT                        | https://github.com/ApeWorX/eth-keyfile   |
| eth-keys     | 0.8.0      | MIT                        | https://github.com/ApeWorX/eth-keys      |
| eth-rlp      | 3.0.0      | MIT                        | https://github.com/ApeWorX/eth-rlp       |
| eth-typing   | 6.0.0      | MIT License                | https://github.com/ethereum/eth-typing   |
| eth-utils    | 6.0.0      | MIT License                | https://github.com/ethereum/eth-utils    |
| eth_abi      | 6.0.0      | MIT                        | https://github.com/ApeWorX/eth-abi       |
| hexbytes     | 2.0.0      | MIT                        | https://github.com/ApeWorX/hexbytes      |
| parsimonious | 0.10.0     | MIT License                | https://github.com/erikrose/parsimonious |
| py-ecc       | 8.0.0      | MIT License                | https://github.com/ethereum/py_ecc       |
| pycryptodome | 3.24.1     | BSD License; Public Domain | https://www.pycryptodome.org             |
| regex        | 2026.11.30 | Apache-2.0 AND CNRI-Python | https://github.com/mrabarnett/mrab-regex |
| rlp          | 5.0.0      | MIT                        | https://github.com/ApeWorX/pyrlp         |
| toolz        | 1.2.0      | BSD-3-Clause               | https://github.com/pytoolz/toolz         |

## Contrato (`contracts/`)

| Componente | Licença | Uso |
|---|---|---|
| `AncoraAuditoria.sol` (nosso) | MIT | Contrato da âncora |
| Foundry (`forge`) | MIT / Apache-2.0 | Ferramenta para compilar e testar; não faz parte da demo |
| Compilador Solidity (`solc`) | GPL-3.0 | Só **ferramenta** de compilação, baixada pelo Foundry; não é distribuída nem incorporada. O bytecode gerado não herda a licença |

Os testes do contrato não usam bibliotecas externas (nem o forge-std): declaram só os cheatcodes de que precisam.

## Como regerar

```bash
python -m venv /tmp/lic && . /tmp/lic/bin/activate
pip install -r requirements.txt pip-licenses
pip-licenses --format=markdown --with-urls --order=name --ignore-packages pip-licenses prettytable wcwidth pip
pip-licenses --fail-on="GPL;LGPL;AGPL;MPL;Mozilla;EPL;CDDL;EUPL;SSPL" --ignore-packages pip-licenses prettytable wcwidth pip
```

O front (P2) deve listar aqui as próprias dependências (por exemplo, com `npx license-checker --summary`).

## Contratos Solidity (pasta `contracts/`)

As bibliotecas dos contratos estão **copiadas** em `contracts/lib/`, só os arquivos usados, com os textos de licença, para o projeto compilar sem `git submodule`:

| Biblioteca | Versão | Licença | Fonte |
|---|---|---|---|
| OpenZeppelin Contracts (AccessControl, ERC20, Pausable, ReentrancyGuard, Math, Strings) | 5.1.0 | MIT | https://github.com/OpenZeppelin/openzeppelin-contracts/tree/v5.1.0 |
| forge-std (só nos testes e scripts) | 1.9.4 | MIT ou Apache-2.0 (usamos sob MIT) | https://github.com/foundry-rs/forge-std/tree/v1.9.4 |
| Foundry (ferramenta, não vai junto) | 1.5.1 | MIT ou Apache-2.0 | https://github.com/foundry-rs/foundry |

Nada copyleft. Os contratos do projeto são MIT (`// SPDX-License-Identifier: MIT`).

## Tipografia do portal

Open Sans Regular e Bold, edição Apache-2.0 do pacote Debian fonts-open-sans. Dados tipográficos © 2010–2011 Google Corporation. Os arquivos locais foram convertidos para WOFF com subconjunto latino. A atribuição e a licença acompanham os arquivos em frontend/src/fonts.
