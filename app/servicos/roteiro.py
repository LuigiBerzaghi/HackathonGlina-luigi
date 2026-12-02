"""Roteiro da demo: as jornadas da Sofia e da família Moretti, passo a passo, como DADOS.

Serve ao front (tour guiado) e ao vídeo. Cada passo diz quem age (persona), qual rota chamar,
com que corpo, o que esperar, o que guardar para os passos seguintes e em que TELA do front ele
acontece (`tela`, os ids de página de frontend/src/app.js). Valores que só existem em tempo de
execução aparecem como {variavel}: o sandbox, o id do caso, o código da mensagem...

O front não precisa executar os passos sozinho: `POST /api/demo/roteiro/{jornada}/passos/{n}`
(servicos/tour.py) executa cada passo no sandbox do visitante e guarda as variáveis.

    guardar: {"caso_id": {"caminho": "caso_id"}}                  -> resposta["caso_id"]
             {"codigo": {"caminho": "0.corpo", "regex": "..."}}   -> 1º grupo da regex em resposta[0]["corpo"]
    corpo:   uma string que é exatamente "{var}" vira o valor guardado (com o tipo original)

O teste tests/test_roteiro.py executa TODAS as jornadas pela API: se o roteiro ficar velho, o teste quebra.
Tudo é FICTÍCIO.
"""
from __future__ import annotations

import copy

from app.servicos import seeds

_doc = seeds.documento
_CODIGO = r"código ([A-Z0-9]{2}-[A-Z0-9]{4})"


def _p(persona, metodo, rota, descricao, corpo=None, espera=200, campos=None, guardar=None, cabecalhos=None,
       fala=None, tela="demo"):
    passo = {"persona": persona, "metodo": metodo, "rota": rota, "descricao": descricao, "corpo": corpo,
             "cabecalhos": cabecalhos or {}, "espera": {"status": espera, "campos": campos or {}},
             "guardar": guardar or {}, "tela": tela}
    if fala:
        passo["fala"] = fala
    return passo


def _t(tela, *args, **kwargs):
    """Atalho: o primeiro argumento é a tela do front onde o passo acontece (ids de frontend/src/app.js)."""
    return _p(*args, tela=tela, **kwargs)


_SANDBOX = _p(None, "POST", "/api/demo/sandbox", "Cria uma cópia só sua das duas famílias (nada a instalar).",
              guardar={"sandbox": {"caminho": "sandbox"}})


def _sofia() -> dict:
    atestado = _doc("pedro", "atestado_obito")
    return {
        "id": "sofia",
        "titulo": "Sofia não sabia de nada",
        "familia": "Almeida",
        "resumo": "António (titular em Aurora) morre. A filha Sofia, que mora em Bruma e não sabia do investimento, "
                  "é avisada com discrição, prova quem é, entende o parecer e escolhe como receber.",
        "passos": [
            _SANDBOX,
            _t("reportDeath", "pedro", "POST", "/api/eventos",
               "Pedro comunica o falecimento do pai, com o atestado fictício.",
               corpo={"titular": "antonio", "jurisdicao_obito": "A", "documentos": [atestado]},
               campos={"estado": "AGUARDANDO_CONFIRMACOES"}, guardar={"caso_id": {"caminho": "caso_id"}},
               fala="Ninguém transfere nada só porque alguém avisou: o evento precisa de pessoas de confiança."),
            _t("guardian", "helena", "POST", "/api/casos/{caso_id}/confirmacoes",
               "Helena, guardiã, confirma o evento.",
               campos={"estado": "AGUARDANDO_CONFIRMACOES"}),
            _t("guardian", "helena", "POST", "/api/casos/{caso_id}/confirmacoes",
               "Helena tenta confirmar de novo: cada guardião conta uma única vez.", espera=422,
               campos={"regra": "confirmacao_unica"}),
            _t("guardian", "rui", "POST", "/api/casos/{caso_id}/confirmacoes", "Rui confirma: 2 de 3. A partilha abre.",
               campos={"estado": "EM_PARTILHA"}),
            _t("access", "sofia", "GET", "/api/caixa-de-entrada",
               "A caixa simulada da Sofia: mensagem discreta, por WhatsApp e e-mail (canais que o pai cadastrou), "
               "sem valores.", guardar={"codigo": {"caminho": "0.corpo", "regex": _CODIGO}},
               fala="A Sofia não sabia de nada. A mensagem não diz quanto nem o quê: só que há um assunto importante."),
            _t("access", "sofia", "POST", "/api/acesso", "Sofia entra no portal com o código da mensagem.",
               corpo={"codigo": "{codigo}"}, guardar={"quinhao": {"caminho": "quinhao_id"}}),
            _t("quinhao", "sofia", "POST", "/api/quinhoes/{quinhao}/identidade",
               "Selfie com pouca luz: semelhança 0,80, abaixo do mínimo de Bruma (0,90). O sistema explica.",
               corpo={"documento": _doc("sofia", "identidade"), "placar_facial_simulado": 0.80},
               espera=422, campos={"regra": "facial_minimo"}),
            _t("quinhao", "sofia", "POST", "/api/quinhoes/{quinhao}/identidade",
               "Nova tentativa (0,95), com identidade e vínculo.",
               corpo={"documento": _doc("sofia", "identidade"), "placar_facial_simulado": 0.95,
                      "outros_documentos": [_doc("sofia", "vinculo")]},
               campos={"estado": "PEDE_DOCUMENTOS"}),
            _t("quinhao", "sofia", "GET", "/api/quinhoes/{quinhao}",
               "O parecer, na voz da Lina: Bruma pede residência fiscal e veda receber na carteira própria. "
               "Aparece também a instrução que o pai deixou para ela.",
               campos={"parecer.resultado": "PEDE_DOCUMENTOS"},
               fala="Cada exigência cita a regra de onde vem. E o recado do pai só aparece depois da identidade."),
            _t("quinhao", "sofia", "POST", "/api/quinhoes/{quinhao}/documentos",
               "Sofia envia o comprovante de residência fiscal.",
               corpo={"documento": _doc("sofia", "residencia_fiscal")}, campos={"estado": "EM_REVISAO"}),
            _t("analyst", "ana", "GET", "/api/analista/fila",
               "Fila da analista: em Bruma a revisão humana é obrigatória."),
            _t("analyst", "ana", "POST", "/api/quinhoes/{quinhao}/revisao",
               "Ana conclui a revisão. Abre o prazo de contestação.",
               corpo={"decisao": "concluir", "justificativa": "Documentos conferidos"},
               campos={"estado": "PRAZO_CONTESTACAO"}),
            _t("simulation", "sofia", "GET", "/api/quinhoes/{quinhao}/simulacao",
               "Portabilidade × resgate × venda no mercado secundário (ponte com o D-9), com a conta explicada.",
               fala="Resgatar hoje custa 5% de penalidade. No secundário, o preço fica entre o valor de resgate e a "
                    "cotação de tela: vendendo a US$ 9,75, a Sofia recebe US$ 457,50 a mais, já pagando o spread."),
            _t("simulation", "sofia", "POST", "/api/quinhoes/{quinhao}/escolha",
               "Sofia escolhe vender no mercado secundário. O cartório põe o quinhão à venda; as cotas ficam "
               "reservadas na carteira bloqueada do pai.",
               corpo={"saida": "venda_secundario"}, campos={"estado": "PRAZO_CONTESTACAO"}),
            _t("quinhao", "sofia", "GET", "/api/quinhoes/{quinhao}",
               "A oferta do quinhão, com a faixa de preço de hoje.",
               campos={"oferta_no_mercado.faixa.referencia_usd": 9.75},
               guardar={"oferta": {"caminho": "oferta_no_mercado.id"}}),
            _t("market", "otto", "POST", "/api/mercado/ofertas/{oferta}/propostas",
               "Otto, sem cadastro, tenta comprar: a carteira dele não está na lista de aprovados.",
               corpo={"preco_por_cota_usd": 9.75}, espera=422, campos={"codigo_bloqueio": 2},
               fala="O mercado é fechado: na rede, uma carteira aprovada é só um endereço com um sim ou um não."),
            _t("market", "ines", "POST", "/api/mercado/ofertas/{oferta}/propostas",
               "Inês propõe US$ 9,49: abaixo do piso, que é o valor de resgate de hoje.",
               corpo={"preco_por_cota_usd": 9.49}, espera=422, campos={"codigo_bloqueio": 20}),
            _t("market", "ines", "POST", "/api/mercado/ofertas/{oferta}/propostas", "Inês propõe US$ 9,75 por cota.",
               corpo={"preco_por_cota_usd": 9.75}, campos={"estado": "PENDENTE"},
               guardar={"proposta": {"caminho": "proposta_id"}}),
            _t("quinhao", "sofia", "POST", "/api/mercado/propostas/{proposta}/aceite", "Sofia aceita a proposta.",
               campos={"estado": "ACEITA"}),
            _t("executor", "eduardo", "POST", "/api/quinhoes/{quinhao}/executar",
               "O executor tenta antes do fim do prazo: bloqueado, com a lista do que falta.",
               cabecalhos={"Idempotency-Key": "tour-sofia-1"}, espera=422, campos={"regra": "condicoes_execucao"}),
            _t("demo", None, "POST", "/api/demo/relogio/avancar", "Avança o relógio da demo em 31 dias.",
               corpo={"dias": 31}),
            _t("executor", "eduardo", "POST", "/api/quinhoes/{quinhao}/executar",
               "Agora sim: uma execução, que é a liquidação da venda. Cotas para a Inês, dólares para a Sofia.",
               cabecalhos={"Idempotency-Key": "tour-sofia-1"},
               campos={"tipo": "venda_secundario", "detalhes.liquido_usd": 28947.5},
               fala="A venda só liquida quando o cartório executa o quinhão: depois do parecer e do prazo."),
            _t("executor", "eduardo", "POST", "/api/quinhoes/{quinhao}/executar",
               "Duplo clique com outra chave: nenhuma execução duplicada.",
               cabecalhos={"Idempotency-Key": "tour-sofia-2"}, espera=409, campos={"erro": "ja_executado"}),
            _t("market", "sofia", "GET", "/api/mercado/minha-carteira", "A carteira da Sofia: US$ 28.947,50 de teste.",
               campos={"dolares_usd": 28947.5}),
            _t("audit", "auditoria", "GET", "/api/auditoria?caso={caso_id}",
               "A trilha do caso: quem fez o quê, quando, de que estado para qual e com qual versão da regra."),
            _t("audit", None, "GET", "/api/auditoria/invariantes",
               "As 11 invariantes conferidas agora: nada fora das regras.",
               campos={"ok": True}),
            _t("audit", None, "POST", "/api/demo/simular-adulteracao",
               "Simula um invasor alterando uma linha antiga da trilha direto no banco (rota de demonstração)."),
            _t("audit", None, "GET", "/api/auditoria/verificar",
               "A cadeia de hash não fecha mais: a adulteração foi detectada.",
               campos={"integra": False},
               fala="Mexeu numa linha antiga, a cadeia de hash quebra. E dá para ancorar o hash numa rede de teste."),
        ],
    }


def _moretti() -> dict:
    return {
        "id": "moretti",
        "titulo": "Luca é menor e a tia contesta",
        "familia": "Moretti",
        "resumo": "Giulia (titular em Bruma) morre. O filho Luca, de 16 anos, mora em Aurora e só recebe em custódia, "
                  "pelo pai, Marco. A irmã Chiara, beneficiária da versão antiga, contesta e o caso inteiro é suspenso.",
        "passos": [
            _SANDBOX,
            _t("reportDeath", "carlos", "POST", "/api/eventos",
               "O assessor comunica o falecimento, com atestado e certidão apostilada (exigência de Bruma).",
               corpo={"titular": "giulia", "jurisdicao_obito": "B",
                      "documentos": [_doc("paolo", "atestado_obito"),
                                     _doc("paolo", "certidao_registro_apostilada")]},
               campos={"estado": "AGUARDANDO_CONFIRMACOES"}, guardar={"caso_id": {"caminho": "caso_id"}}),
            _t("guardian", "paolo", "POST", "/api/casos/{caso_id}/confirmacoes", "Paolo, guardião, confirma."),
            _t("guardian", "elena", "POST", "/api/casos/{caso_id}/confirmacoes", "Elena confirma: partilha aberta.",
               campos={"estado": "EM_PARTILHA"}),
            _t("owner", "giulia", "POST", "/api/titular/instrucoes",
               "Uma tentativa de criar a versão 3 depois do evento é bloqueada (e registrada na trilha).",
               corpo={"indicacoes": [{"beneficiario": "chiara", "percentual": 100}],
                      "guardioes": ["paolo", "elena", "bianchi"]},
               espera=422, campos={"regra": "instrucao_congelada"},
               fala="Depois do evento, a instrução congela. Nenhuma mudança entra pela porta dos fundos."),
            _t("access", "marco", "GET", "/api/caixa-de-entrada",
               "Quem recebe o aviso do Luca é o pai, Marco, representante legal.",
               guardar={"codigo_luca": {"caminho": "0.corpo", "regex": _CODIGO}}),
            _t("access", "luca", "POST", "/api/acesso",
               "Luca, com 16 anos, tenta entrar sozinho: menor nunca age sozinho.",
               corpo={"codigo": "{codigo_luca}"}, espera=403),
            _t("access", "marco", "POST", "/api/acesso", "Marco entra pelo filho.", corpo={"codigo": "{codigo_luca}"},
               guardar={"quinhao_luca": {"caminho": "quinhao_id"}}),
            _t("quinhao", "marco", "POST", "/api/quinhoes/{quinhao_luca}/identidade",
               "Marco prova quem é e envia o vínculo e o documento de representante legal.",
               corpo={"documento": _doc("marco", "identidade"), "placar_facial_simulado": 0.95,
                      "outros_documentos": [_doc("marco", "vinculo"), _doc("marco", "representante_legal")]},
               campos={"estado": "EM_REVISAO"}),
            _t("analyst", "ana", "POST", "/api/quinhoes/{quinhao_luca}/revisao",
               "Ana revisa: menor exige revisão humana.",
               corpo={"decisao": "concluir", "justificativa": "Representante validado"},
               campos={"estado": "PRAZO_CONTESTACAO"}),
            _t("simulation", "marco", "GET", "/api/quinhoes/{quinhao_luca}/simulacao",
               "Para o Luca, a única saída é a conta de custódia até a maioridade: resgate e venda vedados."),
            _t("contest", "chiara", "POST", "/api/casos/{caso_id}/contestacoes",
               "Chiara, beneficiária da versão 1, contesta. Em Bruma a contestação suspende o caso inteiro.",
               corpo={"motivo": "A versão 2 não reflete a vontade da minha irmã."},
               campos={"alcance": "caso"}, guardar={"contestacao": {"caminho": "contestacao_id"}},
               fala="O sistema não decide quem tem razão. Ele suspende e espera quem tem autoridade."),
            _t("executor", "eduardo", "POST", "/api/quinhoes/{quinhao_luca}/executar",
               "Com o caso suspenso, nada é executado.",
               cabecalhos={"Idempotency-Key": "tour-luca-1"}, espera=422, campos={"regra": "condicoes_execucao"}),
            _t("analyst", "ana", "POST", "/api/contestacoes/{contestacao}/decisao",
               "A analista registra a decisão citando um documento externo (acordo fictício). O caso retoma.",
               corpo={"decisao": "improcedente", "justificativa": "Acordo entre as partes",
                      "documento_externo": "ACORDO-FICTICIO-2026-07"}, campos={"estado": "DECIDIDA"}),
            _t("simulation", "marco", "POST", "/api/quinhoes/{quinhao_luca}/escolha",
               "Marco confirma a custódia para o Luca.",
               corpo={"saida": "custodia_menor"}),
            _t("demo", None, "POST", "/api/demo/relogio/avancar",
               "Avança 31 dias (prazo de Bruma: 30).", corpo={"dias": 31}),
            _t("executor", "eduardo", "POST", "/api/quinhoes/{quinhao_luca}/executar",
               "Executa: cotas na custódia do Luca.",
               cabecalhos={"Idempotency-Key": "tour-luca-1"}, campos={"tipo": "custodia_menor"}),
            _t("audit", None, "GET", "/api/auditoria/invariantes",
               "As invariantes continuam valendo (menor nunca resgata).",
               campos={"ok": True}),
        ],
    }


def _extras() -> dict:
    return {
        "id": "extras",
        "titulo": "Alarme falso, guardião que discorda e país novo ao vivo",
        "familia": "Almeida",
        "resumo": "Inatividade só pede prova de vida; guardiões podem discordar; e a Jurisdição C entra sem reprogramar.",
        "passos": [
            _SANDBOX,
            _t("demo", None, "POST", "/api/sistema/verificar-inatividade",
               "António está 95 dias sem acessar: o sistema só pede prova de vida. Nada é transferido."),
            _t("owner", "antonio", "POST", "/api/titular/prova-de-vida", "Do hospital, António toca em 'Estou bem'.",
               campos={"alertas_fechados": 1},
               fala="Inatividade nunca transfere nada. O titular pode estar vivo e internado."),
            _t("reportDeath", "pedro", "POST", "/api/eventos", "Mesmo assim, alguém comunica um falecimento.",
               corpo={"titular": "antonio", "jurisdicao_obito": "A", "documentos": [_doc("pedro", "atestado_obito")]},
               guardar={"caso_id": {"caminho": "caso_id"}}),
            _t("guardian", "beatriz", "POST", "/api/casos/{caso_id}/recusas", "Beatriz, guardiã, discorda do evento.",
               corpo={"motivo": "Falei com ele ontem; está internado, mas vivo."},
               campos={"estado": "AGUARDANDO_CONFIRMACOES"}),
            _t("guardian", "rui", "POST", "/api/casos/{caso_id}/recusas",
               "Rui também discorda: 2 de 3 virou impossível. O caso vai para análise humana.",
               corpo={"motivo": "Ele me ligou hoje."}, campos={"estado": "ANALISE_HUMANA"}),
            _t("owner", "antonio", "POST", "/api/titular/prova-de-vida",
               "António prova que está vivo: o caso é revogado.",
               campos={"caso_revogado": "{caso_id}"}),
            _t("rules", "ana", "GET", "/api/regras/exemplo-C",
               "O YAML da Jurisdição C (Cora), que não vem carregada.",
               guardar={"yaml_c": {"caminho": "yaml"}}),
            _t("rules", None, "POST", "/api/motor/simular", "Antes: o motor não conhece Cora.",
               corpo={"jurisdicao_obito": "A", "residencia": "C", "valor_usd": 30000}, espera=422),
            _t("rules", "ana", "POST", "/api/regras", "A analista cadastra Cora ao vivo, sem reprogramar nada.",
               corpo={"yaml": "{yaml_c}"}, campos={"jurisdicao": "C"},
               fala="País novo é um arquivo novo. O motor não conhece nenhum país pelo nome."),
            _t("rules", None, "POST", "/api/motor/simular",
               "Depois: 3 de 3 guardiões, revisão obrigatória acima de US$ 25 mil, "
               "45 dias de prazo.", corpo={"jurisdicao_obito": "A", "residencia": "C", "valor_usd": 30000},
               campos={"confirmacoes.necessarias": 3, "prazo_contestacao_dias.valor": 45}),
        ],
    }


def _jornadas() -> list[dict]:
    jornadas = copy.deepcopy([_sofia(), _moretti(), _extras()])
    nomes = {p[0]: p[1] for p in seeds.PESSOAS}
    for j in jornadas:
        for i, passo in enumerate(j["passos"], start=1):
            passo["n"] = i
            passo["persona_nome"] = nomes.get(passo["persona"]) if passo["persona"] else "sistema / demo"
    return jornadas


def jornada(jornada_id: str) -> dict | None:
    """Uma jornada pelo id (sofia, moretti, extras), com os passos numerados. None se não existir."""
    return next((j for j in _jornadas() if j["id"] == jornada_id), None)


def roteiro() -> dict:
    jornadas = _jornadas()
    return {
        "aviso": "Roteiro de demonstração. Pessoas, documentos, regras e jurisdições são FICTÍCIOS.",
        "como_usar": (
            "Execute os passos em ordem, num sandbox novo por jornada. Envie X-Sandbox: {sandbox} em toda chamada "
            "e X-Persona: <persona> quando 'persona' não for nulo. Troque cada {variavel} pelo valor guardado em "
            "'guardar' nos passos anteriores. 'espera' diz o status e os campos esperados (caminhos com ponto). "
            "'tela' é a página do front onde o passo acontece. Para o servidor executar cada passo por você, "
            "use POST /api/demo/roteiro/{jornada}/passos/{n} (o passo 1 cria um sandbox novo) e acompanhe em "
            "GET /api/demo/roteiro/{jornada}/progresso."
        ),
        "jornadas": jornadas,
    }
