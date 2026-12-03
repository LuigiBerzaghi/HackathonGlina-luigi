# Front-end do Cartório Digital

Interface SPA sem dependências de build, servida pelo próprio FastAPI em `frontend/dist`.

## Execução local

Na raiz do projeto:

```bash
uvicorn app.main:app --reload
```

Abra `http://localhost:8000`. A API continua disponível em `http://localhost:8000/docs`.

O front envia `X-Sandbox` e `X-Persona` nas rotas que exigem contexto. A sandbox é criada pela API e guardada apenas na sessão do navegador. Os dados das duas famílias, documentos, jurisdições e regras são fictícios.

## Estrutura

- `src/index.html`, `src/styles.css`, `src/app.js`: fontes editáveis.
- `dist/`: cópia estática servida por `app.main`.

Após editar os arquivos em `src/`, copie-os para `dist/` para refletir as alterações servidas pelo FastAPI:

```bash
cp frontend/src/index.html frontend/dist/index.html
cp frontend/src/styles.css frontend/dist/styles.css
cp frontend/src/app.js frontend/dist/app.js
```


## Limitações e auditoria

A demonstração não exige cadastro: **"Experimentar agora"** na página inicial abre o sandbox com contas de teste e jornadas guiadas. O cadastro livre permite abrir um perfil próprio de titular, com posição fictícia inicialmente zerada e prazo de retenção da demo. Um convite individual emitido no sandbox permite vincular a conta a uma persona preexistente. A API verifica o código e o e-mail fictício, registra o uso e devolve o vínculo da pessoa. A senha é local ao navegador. X-Sandbox e X-Persona não são autenticação real; as contas locais não alteram isso. Em produção seria necessário entrega do convite por canal verificado, verificação de identidade e autorização no servidor. A ação de adulteração é exclusiva do sandbox na interface e depende de DEMO_MODE na API. Veja [AUDITORIA.md](AUDITORIA.md).

## Testes

```bash
node frontend/tests/startup.mjs     # regressão com DOM e API simulados
```

Ao mudar `src/`, copie para `dist/` e suba o `?v=` do `index.html` (cache do navegador). O CI (`.github/workflows/testes.yml`) falha se `dist/` estiver diferente de `src/`.
