"""As três máquinas de estados, escritas como DADOS.

Cada máquina é um dicionário  (estado_atual, acao) -> estados_destino_permitidos.
Se o par não está aqui, a transição não existe — ponto. Nenhum código muda
estado sem passar por `servicos.transicoes.transicionar`, que consulta isto.
"""
from __future__ import annotations

ANY = "*"

# ---------------------------------------------------------------- Instrução
INSTRUCAO = {
    ("RASCUNHO", "publicar"): {"VIGENTE"},
    ("VIGENTE", "substituir"): {"SUBSTITUIDA"},
    ("VIGENTE", "revogar"): {"REVOGADA"},
}
INSTRUCAO_FINAIS = {"SUBSTITUIDA", "REVOGADA"}

# ---------------------------------------------------------------- Caso
CASO = {
    ("COMUNICADO", "aceitar_documentos_evento"): {"AGUARDANDO_CONFIRMACOES"},
    ("AGUARDANDO_CONFIRMACOES", "confirmar_evento"): {"EVENTO_CONFIRMADO"},
    ("EVENTO_CONFIRMADO", "abrir_partilha"): {"EM_PARTILHA"},
    ("EM_PARTILHA", "suspender"): {"SUSPENSO"},
    ("SUSPENSO", "retomar"): {"EM_PARTILHA"},
    ("EM_PARTILHA", "encerrar"): {"ENCERRADO"},
    # guardiões recusaram a ponto de ser impossível chegar a k confirmações
    ("AGUARDANDO_CONFIRMACOES", "impasse"): {"ANALISE_HUMANA"},
    ("ANALISE_HUMANA", "arquivar"): {"ARQUIVADO"},   # sucessão segue fora do sistema
    ("ANALISE_HUMANA", "revogar"): {"REVOGADO"},
    # prova de vida do titular: de qualquer estado não final
    ("COMUNICADO", "revogar"): {"REVOGADO"},
    ("AGUARDANDO_CONFIRMACOES", "revogar"): {"REVOGADO"},
    ("EVENTO_CONFIRMADO", "revogar"): {"REVOGADO"},
    ("EM_PARTILHA", "revogar"): {"REVOGADO"},
    ("SUSPENSO", "revogar"): {"REVOGADO"},
}
CASO_FINAIS = {"ENCERRADO", "REVOGADO", "ARQUIVADO"}
CASO_ATIVOS = {"COMUNICADO", "AGUARDANDO_CONFIRMACOES", "EVENTO_CONFIRMADO", "EM_PARTILHA", "SUSPENSO",
               "ANALISE_HUMANA"}

# ---------------------------------------------------------------- Quinhão
_RESULTADOS_PARECER = {"PEDE_DOCUMENTOS", "NEGADO", "EM_REVISAO", "PRAZO_CONTESTACAO"}
QUINHAO = {
    ("LOCALIZANDO", "notificar"): {"NOTIFICADO"},
    ("NOTIFICADO", "verificar_identidade"): {"EM_VERIFICACAO"},
    ("EM_VERIFICACAO", "analisar"): {"EM_ANALISE"},
    ("PEDE_DOCUMENTOS", "analisar"): {"EM_ANALISE"},
    ("EM_ANALISE", "emitir_parecer"): _RESULTADOS_PARECER,
    ("EM_REVISAO", "concluir_revisao"): {"EM_ANALISE"},
    ("EM_REVISAO", "dispensar_revisao"): {"EM_ANALISE"},
    ("EM_REVISAO", "negar"): {"NEGADO"},
    ("PRAZO_CONTESTACAO", "expirar_prazo"): {"PRONTO"},
    ("PRONTO", "executar"): {"EXECUTADO"},
    ("CONTESTADO", "retomar_analise"): {"EM_ANALISE"},
    ("CONTESTADO", "retomar_notificacao"): {"NOTIFICADO"},
    ("CONTESTADO", "decidir_procedente"): {"NEGADO"},
}
# contestar e revogar valem a partir de vários estados
_CONTESTAVEIS = {"NOTIFICADO", "EM_VERIFICACAO", "PEDE_DOCUMENTOS", "EM_REVISAO", "PRAZO_CONTESTACAO", "PRONTO"}
for _e in _CONTESTAVEIS:
    QUINHAO[(_e, "contestar")] = {"CONTESTADO"}
QUINHAO_FINAIS = {"EXECUTADO", "NEGADO", "REVOGADO"}
for _e in {"LOCALIZANDO", "NOTIFICADO", "EM_VERIFICACAO", "EM_ANALISE", "PEDE_DOCUMENTOS",
           "EM_REVISAO", "PRAZO_CONTESTACAO", "PRONTO", "CONTESTADO"}:
    QUINHAO[(_e, "revogar")] = {"REVOGADO"}

MAQUINAS = {"instrucao": INSTRUCAO, "caso": CASO, "quinhao": QUINHAO}


def destinos(maquina: str, estado: str, acao: str) -> set[str]:
    return MAQUINAS[maquina].get((estado, acao), set())


def descrever(maquina: str) -> list[dict]:
    """Para a documentação e para o front desenhar o diagrama."""
    return [
        {"de": de, "acao": acao, "para": sorted(para)}
        for (de, acao), para in sorted(MAQUINAS[maquina].items())
    ]
