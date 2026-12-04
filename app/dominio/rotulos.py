"""Rótulos em português (com acento) para tudo o que a API devolve como código.

O front não precisa inventar nomes: `GET /api/demo/rotulos` entrega este dicionário inteiro.
Também é usado pelo próprio backend (ex.: nome legível das condições de execução).
`tests/test_rotulos.py` confere que todo estado das máquinas e toda ação gravada na trilha têm rótulo:
se alguém criar uma ação nova sem rótulo, o teste quebra.

Tudo é FICTÍCIO.
"""
from __future__ import annotations

ESTADOS = {
    "instrucao": {
        "RASCUNHO": "Rascunho",
        "VIGENTE": "Vigente",
        "SUBSTITUIDA": "Substituída",
        "REVOGADA": "Revogada",
    },
    "caso": {
        "COMUNICADO": "Comunicado (documentos do evento pendentes)",
        "AGUARDANDO_CONFIRMACOES": "Aguardando confirmações",
        "EVENTO_CONFIRMADO": "Evento confirmado",
        "EM_PARTILHA": "Em partilha",
        "SUSPENSO": "Suspenso por contestação",
        "ANALISE_HUMANA": "Em análise humana",
        "ENCERRADO": "Encerrado",
        "REVOGADO": "Revogado (prova de vida)",
        "ARQUIVADO": "Arquivado",
    },
    "quinhao": {
        "LOCALIZANDO": "Localizando o beneficiário",
        "NOTIFICADO": "Beneficiário avisado",
        "EM_VERIFICACAO": "Verificando a identidade",
        "EM_ANALISE": "Em análise",
        "PEDE_DOCUMENTOS": "Documentos pendentes",
        "EM_REVISAO": "Em revisão por analista",
        "NEGADO": "Negado",
        "PRAZO_CONTESTACAO": "Prazo de contestação",
        "PRONTO": "Pronto para execução",
        "EXECUTADO": "Executado",
        "CONTESTADO": "Contestado",
        "REVOGADO": "Revogado (prova de vida)",
    },
    "contestacao": {"ABERTA": "Aberta", "DECIDIDA": "Decidida"},
    "busca_ativa": {"ABERTA": "Aberta", "CONCLUIDA": "Concluída"},
    "alerta_prova_de_vida": {"ABERTO": "Aberto", "RESPONDIDO": "Respondido"},
    "oferta": {
        "ABERTA": "Aberta",
        "COMPROMETIDA": "Proposta aceita (aguarda a execução)",
        "LIQUIDADA": "Liquidada",
        "CANCELADA": "Cancelada",
    },
    "proposta": {
        "PENDENTE": "Pendente",
        "ACEITA": "Aceita",
        "LIQUIDADA": "Liquidada",
        "CANCELADA": "Cancelada",
    },
}

# Ações: as das máquinas de estados (transicionar) e as gravadas direto na trilha (auditoria.registrar).
ACOES = {
    "emitir_convite": "Convite de cadastro emitido",
    "aceitar_convite": "Convite de cadastro utilizado",
    # instrução
    "publicar": "Instrução publicada",
    "substituir": "Instrução substituída por nova versão",
    "revogar": "Revogado",
    # caso
    "comunicar_evento": "Falecimento comunicado",
    "aceitar_documentos_evento": "Documentos do evento aceitos",
    "confirmar": "Guardião confirmou o evento",
    "confirmar_evento": "Evento confirmado pelos guardiões",
    "recusar_evento": "Guardião discordou do evento",
    "impasse": "Impasse: confirmações impossíveis, caso vai para análise humana",
    "arquivar": "Caso arquivado pela analista",
    "abrir_partilha": "Partilha aberta",
    "suspender": "Caso suspenso por contestação",
    "retomar": "Caso retomado",
    "encerrar": "Caso encerrado",
    # quinhão
    "criar_quinhao": "Quinhão criado",
    "notificar": "Beneficiário avisado",
    "usar_codigo": "Código de acesso usado",
    "verificar_identidade": "Identidade verificada",
    "analisar": "Análise iniciada",
    "emitir_parecer": "Parecer emitido",
    "enviar_documento": "Documento enviado",
    "concluir_revisao": "Revisão concluída pela analista",
    "dispensar_revisao": "Revisão dispensada pela analista",
    "negar": "Negado pela analista",
    "escolher_saida": "Forma de recebimento escolhida",
    "expirar_prazo": "Prazo de contestação terminou",
    "executar": "Quinhão executado",
    "contestar": "Contestação registrada",
    "decidir_contestacao": "Contestação decidida pela analista",
    "decidir_procedente": "Contestação procedente",
    "retomar_analise": "Análise retomada",
    "retomar_notificacao": "Aviso ao beneficiário retomado",
    # titular
    "alerta_prova_de_vida": "Pedido de prova de vida (inatividade)",
    "prova_de_vida": "Titular provou que está vivo",
    # assessor
    "abrir_busca_ativa": "Busca ativa aberta pelo assessor",
    "registrar_contato": "Contato do assessor registrado",
    "concluir_busca_ativa": "Busca ativa concluída",
    # mercado secundário (ligação com o D-9)
    "aprovar_carteira": "Carteira aprovada na lista",
    "bloquear_carteira": "Carteira do titular bloqueada para a sucessão",
    "desbloquear_carteira": "Carteira do titular desbloqueada",
    "ofertar": "Cotas postas à venda",
    "propor": "Proposta de compra",
    "aceitar_proposta": "Proposta aceita",
    "cancelar_oferta": "Oferta cancelada",
    "cancelar_proposta": "Proposta cancelada",
    "liquidar": "Venda liquidada",
    "mover_cota": "Movimento de cotas",
    "mover_usd": "Movimento de dólares de teste",
    # regras, auditoria e demo
    "cadastrar_regra": "Regra de jurisdição cadastrada",
    "ancorar_trilha": "Transação de ancoragem registrada",
    "reverter_ancora": "Transação de ancoragem revertida",
    "reconciliar_ancora": "Recibo da ancoragem conferido",
    "abrir_posicao": "Posição de titular aberta",
    "cadastrar_cidadao": "Cadastro de cidadão criado",
    "vincular_carteira": "Endereço de carteira vinculado",
    "criar_sandbox": "Sandbox de demonstração criado",
    "avancar_relogio_demo": "Relógio da demo adiantado",
    "voltar_relogio_demo": "Relógio da demo voltou ao presente",
    "simular_adulteracao_demo": "Adulteração simulada (demonstração)",
}

# Ações recusadas viram "recusado:<acao>" na trilha (a tentativa também fica registrada).
PREFIXOS_ACAO = {"recusado:": "Tentativa recusada: "}

# Nomes das ações pedidas à API (os usados em "recusado:<acao>").
ACOES_DA_API = {
    "abrir_posicao": "abrir posição de titular",
    "emitir_convite": "emitir convite de cadastro",
    "publicar_instrucao": "publicar instrução",
    "revogar_instrucao": "revogar instrução",
    "provar_vida": "provar que está vivo",
    "comunicar_evento": "comunicar falecimento",
    "enviar_documento_evento": "enviar documento do evento",
    "confirmar_evento": "confirmar o evento",
    "recusar_evento": "discordar do evento",
    "arquivar_caso": "arquivar o caso",
    "contestar": "contestar",
    "decidir_contestacao": "decidir contestação",
    "acessar": "entrar com o código",
    "enviar_identidade": "enviar identidade",
    "enviar_documento": "enviar documento",
    "escolher_saida": "escolher a forma de recebimento",
    "revisar": "revisar o quinhão",
    "executar": "executar o quinhão",
    "registrar_contato": "registrar contato",
    "ancorar_trilha": "ancorar a trilha",
    "cadastrar_regra": "cadastrar regra",
    "transferir_cotas": "transferir cotas",
    "ofertar": "pôr cotas à venda",
    "propor": "fazer proposta",
    "aceitar_proposta": "aceitar proposta",
    "liquidar": "liquidar a venda",
    "cancelar_oferta": "cancelar oferta",
    "cancelar_proposta": "cancelar proposta",
    "definir_aprovacao": "aprovar ou reprovar carteira",
    "avancar_relogio": "adiantar o relógio",
    "voltar_relogio": "voltar o relógio",
    "verificar_inatividade": "verificar inatividade",
    "busca_ativa": "atualizar a busca ativa",
    "teste": "ação de teste",
}

DOCUMENTOS = {
    "atestado_obito": "Atestado de óbito",
    "certidao_registro_apostilada": "Certidão de registro apostilada",
    "declaracao_testemunhas": "Declaração de testemunhas",
    "identidade": "Documento de identidade",
    "vinculo": "Prova de vínculo com o titular",
    "residencia_fiscal": "Comprovante de residência fiscal",
    "representante_legal": "Documento de representante legal",
}

SAIDAS = {
    "portabilidade_propria": "Portabilidade para a carteira própria",
    "portabilidade_custodiante": "Portabilidade para um custodiante habilitado",
    "resgate": "Resgate (com penalidade de saída antecipada)",
    "venda_secundario": "Venda no mercado secundário",
    "custodia_menor": "Conta de custódia até a maioridade",
}

CONDICOES = {
    "caso_em_partilha": "Caso em partilha",
    "evento_confirmado": "Evento confirmado pelos guardiões",
    "parecer_aprova": "Parecer aprovado",
    "revisao_concluida": "Revisão humana concluída",
    "prazo_vencido": "Prazo de contestação vencido",
    "sem_contestacao_aberta": "Sem contestação aberta",
    "saida_escolhida": "Forma de recebimento escolhida",
    "menor_em_custodia": "Menor só em custódia",
    "regras_de_transferencia": "Regras de transferência do mercado",
}

ITENS_PARECER = {
    "evento_confirmado": "Evento confirmado",
    "identidade": "Identidade",
    "menor": "Beneficiário menor de idade",
    "representante": "Representante legal",
    "recebimento_direto": "Recebimento na carteira própria",
    "revisao_humana": "Revisão humana",
    # "doc:<tipo>" usa o rótulo de DOCUMENTOS
}

STATUS_ITEM_PARECER = {
    "cumprido": "Cumprido",
    "faltando": "Pendente",
    "bloqueio": "Bloqueado",
    "aviso": "Atenção",
}

RESULTADOS_PARECER = {
    "APROVA": "Aprovado",
    "PEDE_DOCUMENTOS": "Pede documentos",
    "PENDENTE": "Pendente de revisão",
    "NEGA": "Negado",
}

PAPEIS_TRILHA = {
    "titular": "Titular",
    "beneficiario": "Beneficiário",
    "guardiao": "Guardião",
    "parte_interessada": "Parte interessada",
    "cliente": "Cliente",
    "assessor": "Assessor",
    "analista": "Analista",
    "executor": "Executor",
    "auditor": "Auditoria",
    "gestor": "Gestora da lista de carteiras",
    "cartorio": "Cartório",
    "estrutura": "Estrutura Lina Global",
    "sistema": "Sistema",
    "tentativa": "Tentativa",
}

CANAIS = {
    "email": "E-mail",
    "sms": "SMS",
    "whatsapp": "WhatsApp",
    "telefone": "Telefone",
    "presencial": "Presencial",
    "carta": "Carta",
}

RESULTADOS_CONTATO = {
    "localizado": "Falei com a pessoa",
    "sem_resposta": "Sem resposta",
    "dados_desatualizados": "Contato desatualizado",
}

MOVIMENTOS_MERCADO = {
    "emissao": "Emissão",
    "transferencia": "Transferência",
    "sucessao": "Transferência por sucessão",
    "resgate": "Resgate",
    "liquidacao": "Liquidação de venda",
    "pagamento": "Pagamento",
    "spread": "Spread da estrutura",
}

JURISDICOES = {"A": "Aurora (fictícia)", "B": "Bruma (fictícia)", "C": "Cora (fictícia)"}

# Campos do resultado de uma execução (o "recibo" do quinhão). Ids internos e hashes ficam no detalhe técnico.
CAMPOS_EXECUCAO = {
    "saida": "Forma de recebimento",
    "nome": "Forma de recebimento",
    "cotas": "Cotas",
    "bruto_usd": "Valor bruto das cotas (cotação de tela)",
    "tarifa_usd": "Tarifa",
    "carencia_restante_meses": "Carência que falta (meses)",
    "penalidade_percentual": "Penalidade de saída antecipada",
    "penalidade_usd": "Penalidade",
    "penalidade_residual_percentual": "Penalidade que faltava",
    "liquido_usd": "Valor líquido recebido",
    "cotacao_tela_usd": "Cotação de tela por cota",
    "piso_usd": "Piso (valor de resgate de hoje)",
    "preco_referencia_usd": "Preço de referência por cota",
    "preco_por_cota_usd": "Preço por cota (proposta aceita)",
    "desagio_percentual": "Deságio sobre a cotação de tela",
    "desagio_usd": "Deságio total",
    "spread_percentual": "Spread da estrutura",
    "spread_usd": "Spread da estrutura",
    "bruto_venda_usd": "Valor bruto da venda",
    "explicacao": "Como a conta foi feita",
    "comprador": "Carteira de quem comprou",
    "recebedor": "Carteira que recebeu os dólares",
    "de": "Carteira de origem",
    "para": "Carteira de destino",
    "cotas_queimadas": "Cotas resgatadas",
    "movimento": "Movimento na carteira",
    "oferta_id": "Oferta (id interno)",
    "proposta_id": "Proposta (id interno)",
    "movimento_id": "Movimento (id interno)",
    "referencia": "Referência da sucessão (hash)",
}

REVISAO = {"obrigatoria": "Revisão obrigatória", "recomendada": "Revisão recomendada",
           "nao_exigida": "Revisão não exigida"}

# De onde vem uma exigência: a jurisdição (A, B, C) ou um fato do caso.
FONTES = {"recusa_guardiao": "discordância de um guardião", **{k: v.replace(" (fictícia)", "")
                                                                for k, v in JURISDICOES.items()}}

# Família (ou grupo) de cada persona, para o front não misturar as histórias nos seletores.
FAMILIAS = {"almeida": "Família Almeida", "moretti": "Família Moretti", "mercado": "Investidores do mercado",
            "equipe": "Equipe da estrutura"}
FAMILIA_DA_PERSONA = {
    **dict.fromkeys(["antonio", "marta", "sofia", "pedro", "helena", "rui", "joana", "beatriz"], "almeida"),
    **dict.fromkeys(["giulia", "luca", "marco", "chiara", "paolo", "elena", "bianchi"], "moretti"),
    **dict.fromkeys(["ines", "otto"], "mercado"),
    **dict.fromkeys(["carlos", "ana", "bruno", "eduardo", "auditoria"], "equipe"),
}

# Papel de cada persona na história da demo e a tela do front por onde ela começa.
# As telas são os ids de página do front (frontend/src/app.js).
PERSONAS = {
    "antonio": ("Titular da família Almeida (Aurora)", "owner"),
    "marta": ("Beneficiária só da versão 1 do António", "services"),
    "sofia": ("Beneficiária, filha do António (mora em Bruma)", "access"),
    "pedro": ("Beneficiário, filho do António; comunica o falecimento", "reportDeath"),
    "helena": ("Guardiã do António", "guardian"),
    "rui": ("Guardião do António", "guardian"),
    "joana": ("Ex-guardiã do António (saiu na versão 3)", "services"),
    "beatriz": ("Guardiã do António", "guardian"),
    "giulia": ("Titular da família Moretti (Bruma)", "owner"),
    "luca": ("Beneficiário menor de idade, filho da Giulia", "access"),
    "marco": ("Representante legal do Luca", "access"),
    "chiara": ("Beneficiária da versão 1 da Giulia; pode contestar", "contest"),
    "paolo": ("Guardião da Giulia", "guardian"),
    "elena": ("Guardiã da Giulia", "guardian"),
    "bianchi": ("Guardião da Giulia", "guardian"),
    "ines": ("Investidora com carteira aprovada (compra no mercado)", "market"),
    "otto": ("Investidor sem cadastro (carteira não aprovada)", "market"),
    "carlos": ("Assessor da estrutura (busca ativa e documentos)", "assessor"),
    "ana": ("Analista (revisão, contestação e regras)", "analyst"),
    "bruno": ("Analista", "analyst"),
    "eduardo": ("Executor (execução dos quinhões)", "executor"),
    "auditoria": ("Auditoria interna (trilha e invariantes)", "audit"),
}

TELAS = {
    "home", "services", "faq", "demo", "access", "inbox", "myShares", "quinhao", "simulation",
    "publicBeneficiary", "reportDeath", "protocol", "owner", "guardian", "contest", "assessor",
    "analyst", "executor", "market", "audit", "rules", "machines", "cases",
}


def estado(maquina: str, codigo: str) -> str:
    """Rótulo de um estado de uma máquina (EM_PARTILHA -> "Em partilha")."""
    return ESTADOS.get(maquina, {}).get(codigo, codigo.replace("_", " ").capitalize())


def br(numero: float, casas: int = 2) -> str:
    """Número no formato brasileiro: 0.9 -> "0,90"; 3000 (casas=0) -> "3.000"."""
    return f"{numero:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def acao(codigo: str) -> str:
    """Rótulo de uma ação da trilha, inclusive as recusadas ("recusado:<acao da API>")."""
    for prefixo, texto in PREFIXOS_ACAO.items():
        if codigo.startswith(prefixo):
            resto = codigo[len(prefixo):]
            return texto + ACOES_DA_API.get(resto, ACOES.get(resto, resto.replace("_", " ")))
    return ACOES.get(codigo, codigo.replace("_", " "))


def tudo() -> dict:
    return {
        "aviso": "Rótulos de exibição. Pessoas, regras e jurisdições são FICTÍCIAS.",
        "estados": ESTADOS,
        "acoes": ACOES,
        "prefixos_acao": PREFIXOS_ACAO,
        "acoes_da_api": ACOES_DA_API,
        "documentos": DOCUMENTOS,
        "saidas": SAIDAS,
        "condicoes_execucao": CONDICOES,
        "itens_parecer": ITENS_PARECER,
        "status_item_parecer": STATUS_ITEM_PARECER,
        "resultados_parecer": RESULTADOS_PARECER,
        "papeis_trilha": PAPEIS_TRILHA,
        "canais": CANAIS,
        "resultados_contato": RESULTADOS_CONTATO,
        "movimentos_mercado": MOVIMENTOS_MERCADO,
        "jurisdicoes": JURISDICOES,
        "campos_execucao": CAMPOS_EXECUCAO,
        "revisao": REVISAO,
        "fontes": FONTES,
        "familias": FAMILIAS,
        "como_usar": ("Estados: estados[<máquina>][<ESTADO>]. Ação da trilha: acoes[<acao>]; se começar com "
                      "'recusado:', use prefixos_acao['recusado:'] + acoes_da_api[<resto>]. Item do parecer "
                      "'doc:<tipo>': documentos[<tipo>]."),
    }
