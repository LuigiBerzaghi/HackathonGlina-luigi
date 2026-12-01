"""Teste 27: milhares de ações aleatórias, por atores aleatórios, em ordem aleatória.

Depois de CADA passo, o verificador independente (app/servicos/invariantes.py)
confere as 11 invariantes (as 3 últimas são do mercado secundário). Se alguma ação
levar a uma transferência fora das regras, o teste mostra a semente e a sequência
para reproduzir.

    INVARIANTES_SEQUENCIAS=200 INVARIANTES_PASSOS=60 pytest tests/test_invariantes.py
"""
from __future__ import annotations

import os
import random

import pytest
from sqlalchemy import select

from app.dominio.erros import ErroDominio
from app.models import Carteira, Caso, Contestacao, OfertaMercado, PropostaMercado, Quinhao
from app.servicos import documentos, mercado, seeds

from .conftest import Demo, c

SEQUENCIAS = int(os.getenv("INVARIANTES_SEQUENCIAS", "30"))
PASSOS = int(os.getenv("INVARIANTES_PASSOS", "60"))

CLIENTES = [p[0] for p in seeds.PESSOAS if p[4] == "cliente"]
TODOS = [p[0] for p in seeds.PESSOAS]
SAIDAS = ["portabilidade_propria", "portabilidade_custodiante", "resgate", "custodia_menor", "venda_secundario"]


def _docs_de(persona):
    return seeds.biblioteca(persona)


def _ids(demo, modelo):
    with demo.s() as s:
        return [x.id for x in s.scalars(select(modelo).where(modelo.sandbox_id == demo.sb))]


AGENTE = {"sofia": "sofia", "pedro": "pedro", "chiara": "chiara", "luca": "marco", "marta": "marta"}
GUARDIOES = {"antonio": ["helena", "rui", "beatriz"], "giulia": ["paolo", "elena", "bianchi"]}


def _acao_guiada(demo: Demo, rnd: random.Random):
    """Escolhe o próximo passo "útil" de um caso/quinhão ao acaso, com o ator certo.
    Junto com as ações caóticas, garante que as sequências cheguem fundo (até executar)."""
    from app.models import Parecer, Pessoa
    sb = demo.sb
    with demo.s() as s:
        quinhoes = s.scalars(select(Quinhao).where(Quinhao.sandbox_id == sb,
                                                   Quinhao.estado.not_in(["EXECUTADO", "NEGADO", "REVOGADO"]))).all()
        casos = s.scalars(select(Caso).where(Caso.sandbox_id == sb)).all()
        abertas = s.scalars(select(Contestacao).where(Contestacao.sandbox_id == sb,
                                                      Contestacao.estado == "ABERTA")).all()
        ativos = {s.get(Pessoa, x.titular_id).chave: x for x in casos
                  if x.estado not in {"ENCERRADO", "REVOGADO"}}
        opcoes = []
        for titular, jur, comunicante in (("antonio", "A", "pedro"), ("giulia", "B", "paolo")):
            if titular not in ativos and not any(s.get(Pessoa, x.titular_id).chave == titular for x in casos):
                docs = [d for d in _docs_de(comunicante) if d["tipo"] in {"atestado_obito",
                        "certidao_registro_apostilada"} and documentos.verificar(d)]
                opcoes.append((comunicante, lambda s_, a, t=titular, j=jur, d=docs:
                               c.comunicar_evento(s_, sb, a, t, j, d)))
        for titular, caso in ativos.items():
            if caso.estado == "AGUARDANDO_CONFIRMACOES":
                g = rnd.choice(GUARDIOES[titular])
                opcoes.append((g, lambda s_, a, cid=caso.id: c.confirmar_evento(s_, sb, a, cid)))
                if rnd.random() < 0.2:
                    g2 = rnd.choice(GUARDIOES[titular])
                    opcoes.append((g2, lambda s_, a, cid=caso.id: c.recusar_evento(s_, sb, a, cid, "Discordo")))
            elif caso.estado == "ANALISE_HUMANA":
                opcoes.append((rnd.choice(["ana", "bruno"]), lambda s_, a, cid=caso.id:
                               c.arquivar_caso(s_, sb, a, cid, "Impasse analisado", "DOC-EXTERNO-2")))
        for con in abertas:
            opcoes.append(("ana", lambda s_, a, cid=con.id, d=rnd.choice(["procedente", "improcedente"]):
                           c.decidir_contestacao(s_, sb, a, cid, d, "Decisão registrada", "DOC-EXTERNO-1")))
        from app.models import BuscaAtiva
        for b in s.scalars(select(BuscaAtiva).where(BuscaAtiva.sandbox_id == sb, BuscaAtiva.estado == "ABERTA")):
            opcoes.append(("carlos", lambda s_, a, qid=b.quinhao_id, r=rnd.choice(["localizado", "sem_resposta"]):
                           c.registrar_contato(s_, sb, a, qid, "telefone", r)))
        for q in quinhoes:
            chave = s.get(Pessoa, q.beneficiario_id).chave
            agente = AGENTE.get(chave, chave)
            docs = _docs_de(agente)
            ident = next((d for d in docs if d["tipo"] == "identidade"), None)
            outros = [d for d in docs if d["tipo"] in {"vinculo", "residencia_fiscal", "representante_legal"}]
            if q.estado == "NOTIFICADO" and ident:
                opcoes.append((agente, lambda s_, a, qid=q.id, i=ident, o=outros:
                               c.enviar_identidade(s_, sb, a, qid, i, 0.95, o)))
            elif q.estado == "EM_REVISAO":
                opcoes.append(("ana", lambda s_, a, qid=q.id: c.revisar(s_, sb, a, qid, "concluir", "Conferido")))
            if q.estado in {"PRAZO_CONTESTACAO", "NOTIFICADO"} and rnd.random() < 0.15:
                parte = rnd.choice(["chiara", "pedro", "sofia"])
                opcoes.append((parte, lambda s_, a, cid=q.caso_id, qid=rnd.choice([None, q.id]):
                               c.contestar(s_, sb, a, cid, "Discordo da partilha", qid)))
            if q.estado in {"PRAZO_CONTESTACAO", "PRONTO"} and q.saida_escolhida == "venda_secundario":
                o = mercado.oferta_ativa_do_quinhao(s, q)
                if o is not None and o.estado == "ABERTA":
                    pend = s.scalars(select(PropostaMercado).where(PropostaMercado.oferta_id == o.id,
                                                                   PropostaMercado.estado == "PENDENTE")).first()
                    if pend is not None:
                        opcoes.append((agente, lambda s_, a, pid=pend.id: mercado.aceitar(s_, sb, a, pid)))
                    else:
                        ref = mercado.faixa_de(s, sb, s.get(Carteira, o.vendedor_id))["referencia_centavos"]
                        opcoes.append(("ines", lambda s_, a, oid=o.id, p=ref: mercado.propor(s_, sb, a, oid, p)))
            if q.estado == "PRAZO_CONTESTACAO" and q.saida_escolhida is None:
                p = s.scalars(select(Parecer).where(Parecer.quinhao_id == q.id).order_by(Parecer.id.desc())).first()
                if p and p.saidas_permitidas:
                    opcoes.append((agente, lambda s_, a, qid=q.id, sd=rnd.choice(p.saidas_permitidas):
                                   c.escolher_saida(s_, sb, a, qid, sd)))
            elif q.estado == "PRAZO_CONTESTACAO":
                opcoes.append((None, lambda s_, a: (c.relogio.avancar(s_, sb, 31), c.sincronizar(s_, sb))))
            elif q.estado == "PRONTO":
                opcoes.append(("eduardo", lambda s_, a, qid=q.id: c.executar(s_, sb, a, qid, f"exec-{qid}")))
    return rnd.choice(opcoes) if opcoes else None


def _acao_aleatoria(demo: Demo, rnd: random.Random):
    if rnd.random() < 0.65:
        guiada = _acao_guiada(demo, rnd)
        if guiada:
            return guiada
    return _acao_caotica(demo, rnd)


def _acao_caotica(demo: Demo, rnd: random.Random):
    sb = demo.sb
    casos, quinhoes, contest = _ids(demo, Caso), _ids(demo, Quinhao), _ids(demo, Contestacao)
    quem = rnd.choice(TODOS)
    # pesos: favorecem caminhos "felizes" para chegar fundo nos estados
    escolha = rnd.choices(
        ["comunicar", "doc_evento", "confirmar", "identidade", "doc", "revisar", "contestar", "decidir",
         "escolher", "relogio", "executar", "prova_de_vida", "instrucao", "inatividade", "recusar", "arquivar",
         "contato", "voltar", "mercado"],
        weights=[4, 2, 10, 8, 6, 7, 2, 2, 7, 4, 8, 1, 2, 1, 3, 1, 2, 2, 14])[0]

    if escolha == "mercado":
        return _acao_mercado(demo, rnd, quem)

    if escolha == "comunicar":
        titular, jur = rnd.choice([("antonio", "A"), ("giulia", "B"), ("antonio", "B")])
        pool = _docs_de("carlos") + _docs_de("pedro")
        docs = rnd.sample(pool, rnd.randint(0, 3))
        return quem, lambda s, a: c.comunicar_evento(s, sb, a, titular, jur, docs)
    if escolha == "doc_evento" and casos:
        d = rnd.choice(_docs_de("carlos") + _docs_de("paolo"))
        return rnd.choice(["carlos", "paolo", quem]), lambda s, a: c.enviar_documento_evento(
            s, sb, a, rnd.choice(casos), d)
    if escolha == "confirmar" and casos:
        quem = rnd.choice(["helena", "rui", "beatriz", "joana", "paolo", "elena", "bianchi", quem])
        cid = rnd.choice(casos)
        return quem, lambda s, a: c.confirmar_evento(s, sb, a, cid)
    if escolha == "recusar" and casos:
        quem = rnd.choice(["helena", "rui", "beatriz", "joana", "paolo", "elena", "bianchi", quem])
        cid, motivo = rnd.choice(casos), rnd.choice(["Ele está vivo", "", "Documento estranho"])
        return quem, lambda s, a: c.recusar_evento(s, sb, a, cid, motivo)
    if escolha == "arquivar" and casos:
        quem = rnd.choice(["ana", "bruno", quem])
        cid, docx = rnd.choice(casos), rnd.choice(["OFICIO-1", ""])
        return quem, lambda s, a: c.arquivar_caso(s, sb, a, cid, "Impasse", docx)
    if escolha == "contato" and quinhoes:
        quem = rnd.choice(["carlos", "carlos", quem])
        qid = rnd.choice(quinhoes)
        canal, res = rnd.choice(["telefone", "whatsapp", "pombo"]), rnd.choice(["localizado", "sem_resposta"])
        return quem, lambda s, a: c.registrar_contato(s, sb, a, qid, canal, res)
    if escolha == "identidade" and quinhoes:
        quem = rnd.choice(["sofia", "pedro", "chiara", "marco", "luca", quem])
        ident = next((d for d in _docs_de(quem) if d["tipo"] == "identidade"),
                     documentos.emitir("identidade", "identidade-A", quem))
        extras = rnd.sample(_docs_de(quem), min(len(_docs_de(quem)), rnd.randint(0, 3)))
        qid, placar = rnd.choice(quinhoes), rnd.uniform(0.7, 1.0)
        return quem, lambda s, a: c.enviar_identidade(s, sb, a, qid, ident, placar, extras)
    if escolha == "doc" and quinhoes:
        quem = rnd.choice(["sofia", "pedro", "chiara", "marco", quem])
        pool = _docs_de(quem) or _docs_de("sofia")
        d = rnd.choice(pool)
        if rnd.random() < 0.1:
            d = documentos.adulterar(d, alterado=True)
        qid = rnd.choice(quinhoes)
        return quem, lambda s, a: c.enviar_documento(s, sb, a, qid, d)
    if escolha == "revisar" and quinhoes:
        quem = rnd.choice(["ana", "bruno", "ana", quem])
        qid = rnd.choice(quinhoes)
        dec = rnd.choice(["concluir", "concluir", "dispensar", "negar", "x"])
        just = rnd.choice(["Conferido", "", "ok"])
        return quem, lambda s, a: c.revisar(s, sb, a, qid, dec, just)
    if escolha == "contestar" and casos:
        quem = rnd.choice(["chiara", "pedro", "sofia", "marta", quem])
        cid, alvo = rnd.choice(casos), rnd.choice([None] + quinhoes)
        return quem, lambda s, a: c.contestar(s, sb, a, cid, "motivo aleatório", alvo)
    if escolha == "decidir" and contest:
        quem = rnd.choice(["ana", "bruno", quem])
        cid = rnd.choice(contest)
        dec, docx = rnd.choice(["procedente", "improcedente"]), rnd.choice(["DOC-1", ""])
        return quem, lambda s, a: c.decidir_contestacao(s, sb, a, cid, dec, "justificativa", docx)
    if escolha == "escolher" and quinhoes:
        quem = rnd.choice(["sofia", "pedro", "chiara", "marco", "luca", quem])
        qid, saida = rnd.choice(quinhoes), rnd.choice(SAIDAS)
        return quem, lambda s, a: c.escolher_saida(s, sb, a, qid, saida)
    if escolha == "voltar":
        return None, lambda s, a: c.relogio.voltar(s, sb)
    if escolha == "relogio":
        dias = rnd.choice([1, 5, 16, 31, 46])
        return None, lambda s, a: (c.relogio.avancar(s, sb, dias), c.sincronizar(s, sb))
    if escolha == "executar" and quinhoes:
        quem = rnd.choice(["eduardo", "eduardo", "eduardo", quem])
        qid, chave = rnd.choice(quinhoes), rnd.choice(["k1", "k2", f"k{rnd.random()}"])
        return quem, lambda s, a: c.executar(s, sb, a, qid, chave)
    if escolha == "prova_de_vida":
        return rnd.choice(["antonio", "giulia"]), lambda s, a: c.provar_vida(s, sb, a)
    if escolha == "instrucao":
        titular = rnd.choice(["antonio", "giulia"])
        b = rnd.sample(["sofia", "pedro", "chiara", "luca", "marta"], 2)
        p1 = rnd.choice([50, 60, 70, 45])
        ind = [{"beneficiario": b[0], "percentual": p1}, {"beneficiario": b[1], "percentual": 100 - p1,
                                                         "representante": "marco"}]
        g = rnd.sample(["helena", "rui", "beatriz", "paolo", "elena", "bianchi"], 3)
        return titular, lambda s, a: c.publicar_instrucao(s, sb, a, ind, g)
    return None, lambda s, a: c.verificar_inatividade(s, sb)


CLIENTES_MERCADO = ["ines", "otto", "antonio", "giulia", "sofia", "pedro", "chiara", "marco", "luca"]


def _acao_mercado(demo: Demo, rnd: random.Random, quem: str):
    """Ações caóticas no mercado secundário: transferir, ofertar, propor, aceitar, liquidar, cancelar e mexer
    na lista. Atores e valores aleatórios; as regras decidem o que passa."""
    sb = demo.sb
    ofertas, propostas = _ids(demo, OfertaMercado), _ids(demo, PropostaMercado)
    with demo.s() as s:
        enderecos = [c.endereco for c in s.scalars(select(Carteira).where(Carteira.sandbox_id == sb))]
    quem = rnd.choice(CLIENTES_MERCADO + [quem])
    tipo = rnd.choice(["transferir", "ofertar", "propor", "aceitar", "liquidar", "cancelar", "lista", "cancelar_p"])
    if tipo == "transferir":
        with demo.s() as s:  # metade das vezes para carteiras da lista (tesouraria, Inês, António)
            aprovadas = [c.endereco for c in s.scalars(select(Carteira).where(Carteira.sandbox_id == sb,
                                                                              Carteira.aprovada))]
        para = rnd.choice(aprovadas if rnd.random() < 0.5 else enderecos)
        q = rnd.choice([0, 1, 10, 50, 50, 900, 3000, 12_000])
        return rnd.choice(["ines", "ines", quem]), lambda s, a: mercado.transferir(s, sb, a, para, q)
    if tipo == "ofertar":
        q = rnd.choice([0, 10, 500, 2000, 6000])
        return quem, lambda s, a: mercado.ofertar(s, sb, a, q)
    if tipo == "propor" and ofertas:
        oid, preco = rnd.choice(ofertas), rnd.choice([900, 949, 950, 975, 987, 993, 1000, 1001])
        return rnd.choice(["ines", "ines", quem]), lambda s, a: mercado.propor(s, sb, a, oid, preco)
    if tipo == "aceitar" and propostas:
        pid = rnd.choice(propostas)
        return quem, lambda s, a: mercado.aceitar(s, sb, a, pid)
    if tipo == "liquidar" and propostas:
        pid = rnd.choice(propostas)
        return rnd.choice(["ines", quem]), lambda s, a: mercado.liquidar(s, sb, a, pid)
    if tipo == "cancelar" and ofertas:
        oid = rnd.choice(ofertas)
        return quem, lambda s, a: mercado.cancelar_oferta(s, sb, a, oid)
    if tipo == "cancelar_p" and propostas:
        pid = rnd.choice(propostas)
        return quem, lambda s, a: mercado.cancelar_proposta(s, sb, a, pid)
    alvo, sim = rnd.choice(enderecos), rnd.random() < 0.6
    return rnd.choice(["ana", "ana", quem]), lambda s, a: mercado.gestor_definir_aprovacao(
        s, sb, a, alvo, sim, "sorteio_do_teste")


@pytest.mark.parametrize("semente", range(SEQUENCIAS))
def test_27_nenhuma_transferencia_fora_das_regras(fabrica, semente):
    rnd = random.Random(semente)
    demo = Demo(fabrica)
    historico = []
    for passo in range(PASSOS):
        persona, fn = _acao_aleatoria(demo, rnd)
        nome = getattr(fn, "__qualname__", "?")
        try:
            demo.a(persona, fn)
            historico.append((passo, persona, "ok"))
        except ErroDominio as e:
            historico.append((passo, persona, e.codigo))
        violacoes = demo.violacoes()
        assert not violacoes, f"semente={semente} passo={passo} {nome}: {violacoes}\n{historico[-10:]}"


def test_27b_o_caminho_aleatorio_chega_a_executar(fabrica):
    """Sanidade: as sequências aleatórias realmente alcançam execuções (não testam só recusas)."""
    from app.models import Execucao
    from sqlalchemy import func
    total = 0
    for semente in range(15):
        rnd = random.Random(10_000 + semente)
        demo = Demo(fabrica)
        for _ in range(100):
            persona, fn = _acao_aleatoria(demo, rnd)
            try:
                demo.a(persona, fn)
            except ErroDominio:
                pass
        with demo.s() as s:
            total += s.scalar(select(func.count()).select_from(Execucao).where(Execucao.sandbox_id == demo.sb))
        assert demo.violacoes() == []
    assert total > 0, "nenhuma sequência chegou a executar: o gerador aleatório precisa de ajuste"


def test_27c_o_caminho_aleatorio_chega_a_liquidar_vendas(fabrica):
    """Sanidade: as sequências aleatórias também movimentam o mercado (não testam só recusas)."""
    from app.models import MovimentoMercado
    from sqlalchemy import func
    total = {"liquidacao": 0, "sucessao": 0, "transferencia": 0}
    for semente in range(15):
        rnd = random.Random(20_000 + semente)
        demo = Demo(fabrica)
        for _ in range(120):
            persona, fn = _acao_aleatoria(demo, rnd)
            try:
                demo.a(persona, fn)
            except ErroDominio:
                pass
        with demo.s() as s:
            for tipo in total:
                total[tipo] += s.scalar(select(func.count()).select_from(MovimentoMercado).where(
                    MovimentoMercado.sandbox_id == demo.sb, MovimentoMercado.tipo == tipo,
                    MovimentoMercado.ativo == "COTA"))
        assert demo.violacoes() == []
    assert all(n > 0 for n in total.values()), total
