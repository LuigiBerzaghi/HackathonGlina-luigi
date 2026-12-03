# Portal por perfil — front-end

A página inicial segue a lógica de serviços do Alistamento Militar Online (https://alistamento.eb.mil.br): entrada por necessidade, orientações e etapas. A identidade visual é própria, sem marca oficial. Ícones SVG originais no estilo linear consultado no Flaticon (https://www.flaticon.com/br/icones-gratis/biblioteca); não foram incluídos arquivos licenciados por terceiros, pois o edital exige licenças permissivas e permite cessão da solução.

- Cidadão / beneficiário: acesso por código, caixa de entrada, quinhões, comunicação e protocolo, contestação.
- Titular: instruções, beneficiários, guardiões e prova de vida.
- Guardião: confirmação/discordância e protocolo. Paolo pode entrar como cidadão para comunicar o evento Moretti. A contestação é exclusiva de partes interessadas, conforme a API.
- Sandbox: área de avaliação com todas as personas, rotinas, relógio, auditoria e regras. O acesso é explícito pelo cabeçalho.
- O portal usa uma cópia de dados distinta da demonstração guiada, mas não exibe controles de simulação. Sair encerra o perfil visual, não apaga os dados de teste. A API identifica a pessoa pelo código individual e pelo e-mail fictício do convite, não constitui autenticação real; a filtragem visual não substitui autorização na API. A classificação de papéis é baseada nos perfis semeados. Não inserir dados reais.

## Verificação manual
1. Em uma aba anônima, abrir o sandbox, selecionar António e gerar o convite de cadastro. Sair do sandbox, abrir Entrar → Criar conta, usar o e-mail e o código exibidos e selecionar Titular: apenas Minha sucessão e navegação geral.
2. Sair, entrar como Pedro (cidadão): comunicar falecimento e acompanhar protocolo; não confirmar o próprio evento.
3. Sair, entrar como Helena ou Rui (guardião): confirmar/discordar caso autorizado. O comunicado e as manifestações ficam na mesma sandbox.
4. Sair, entrar como Sofia (beneficiária): caixa de entrada, código e quinhões; não mostrar serviços de titular ou equipe.
5. Entrar no sandbox pelo topo: alternar perfis de equipe, avançar relógio, auditar e consultar regras. Sair retorna ao portal.
6. Verificar em celular e desktop, uso por teclado e contraste.

## Sessão de usabilidade

Comece com uma pessoa que ainda não conhece o portal. Peça que encontre o serviço para quem acredita ser beneficiário e que explique o que a resposta permite concluir. Em seguida, entregue um convite fictício de titular e peça que consulte o valor estimado de um beneficiário e encontre uma pessoa de outra família ao editar a instrução. Registre por tarefa se concluiu sem ajuda, onde hesitou e qual mensagem esperava encontrar. Repita com outra pessoa em celular e registre a largura da tela e o tema usado.
