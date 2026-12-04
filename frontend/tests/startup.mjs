// Testes de regressão de inicialização, com DOM e API simulados.
import { readFile } from 'node:fs/promises';
import { webcrypto } from 'node:crypto';

async function checkStartup(source) {
  const makeElement = (dataset = {}) => ({
    dataset, hidden: false, innerHTML: '', textContent: '',
    classList: { toggle() {}, add() {}, remove() {} },
    setAttribute() {}, removeAttribute() {}, addEventListener() {}, focus() {}, appendChild() {},
    querySelector() { return null; },
    querySelectorAll(sel) { if (sel === '[data-sandbox-guardian]') return []; return [{dataset:{page:'owner'}},{dataset:{page:'faq'}}]; }
  });
  function fixture(saved = {}, responses = {}) {
    const required = ['mainContent','personaControl','demoRibbon','portalAccount','exitPortal','enterPortal','sandboxEntry','personaSelect','sandboxLabel','newSandbox','menuToggle','contrastToggle','fontUp','fontDown','toastRegion','mobileMenu'];
    const els = Object.fromEntries(required.map(id => ['#'+id, makeElement()]));
    const footer = [makeElement({page:'audit'}),makeElement({page:'faq'})];
    const doc = {
      body:makeElement(), documentElement:{style:{}},
      querySelector(sel) { return els[sel] || (sel === 'footer [data-page]' ? footer[0] : null); },
      querySelectorAll(sel) { return sel === 'footer [data-page]' ? footer : sel === '.nav-link' ? [makeElement({page:'home'})] : []; },
      addEventListener() {}, createElement() { return makeElement(); }
    };
    const accounts = new Map(Object.entries(saved.accounts || {}));
    const win = { crypto: webcrypto, localStorage: {getItem(k){return accounts.get(k)||null;},setItem(k,v){accounts.set(k,v);}}, sessionStorage: { getItem(k) { return saved[k] || null; }, setItem(k,v) { saved[k]=v; } }, setTimeout() {} };
    let calls = [], timeouts = [], requests = [];
    const fetch = async (path, options) => {
      calls.push(path); requests.push({path, ...options});
      let body = Object.hasOwn(responses,path)?responses[path]:path.endsWith('/personas')?[{chave:'pedro',nome:'Pedro',tipo:'cliente'}]:{};
      if (typeof body === 'function') body = await body(options);
      const status = body?.httpStatus || 200;
      return {ok:status>=200&&status<300,status,text:async()=>JSON.stringify(body)};
    };
    const start = source.replace('  loadSession().catch(error => {','  return { loadSession, enterDemo, openLogin, render, state, validateIndications, beneficiaryRow, renderLanding, renderLogin, applyAccessibility, registerAccount, authenticateAccount, linkAccount, finishPortalLogin, renderAccess, renderOffer, renderMarket, renderOwner, renderQuinhao, renderRules, renderDemo, allowedPage, titleCase, tourPage, renderMachines, renderAudit, renderContest, renderReceipt, refusalHtml, rotulo, est, validatePublicContact, renderPublicBeneficiary, renderAnalyst, renderExecutor };\n  loadSession().catch(error => {');
    if (start === source) throw Error('Test hook missing');
    const app = new Function('document','window','fetch','AbortController','setTimeout','clearTimeout','TextEncoder',start.replace('(() => {','return (() => {'))(doc,win,fetch,class {signal={};abort(){}},(_fn,ms)=>{timeouts.push(ms);return 1;},()=>{},TextEncoder);
    return {app,root:els['#mainContent'],footer,calls,timeouts,requests};
  }
  function assert(ok, msg) { if (!ok) throw Error(msg); }
  const demoPeople = [{chave:'pedro',nome:'Pedro',tipo:'cliente'}];
  const ready = {'/api/demo/personas?incluir_perfis=true':demoPeople,'/api/saude':{ok:true},'/api/demo/sandbox':{sandbox:'novo',personas:demoPeople},'/api/demo/relogio':{},'/api/demo/roteiro':{jornadas:[]}};
  const boot = fixture({},ready);
  const first = boot.app.enterDemo();
  assert(boot.root.innerHTML.includes('Preparando seu ambiente'),'Feedback de inicialização ausente');
  const second = boot.app.enterDemo();
  assert(first===second,'Inicialização duplicada');
  await Promise.all([first,second]);
  assert(boot.calls.filter(p=>p==='/api/demo/sandbox').length===1,'POST de criação duplicado');
  assert(boot.calls.indexOf('/api/saude')<boot.calls.indexOf('/api/demo/sandbox')&&boot.timeouts.includes(90000)&&boot.timeouts.includes(60000),'Aquecimento e timeout ausentes');
  assert(boot.root.innerHTML.includes('Ambiente de demonstração')&&boot.app.state.mode==='sandbox','Sandbox não abriu');
  assert(boot.requests.every(r=>r.cache==='no-store'),'API pode reutilizar uma resposta 410 ou dados de outro sandbox');
  assert(!boot.requests.find(r=>r.path==='/api/demo/roteiro').headers['X-Sandbox'],'Roteiro público não deve depender de sessão');
  const unavailable = fixture({}, {...ready,'/api/saude':{httpStatus:503,mensagem:'Servidor indisponível'}});
  await unavailable.app.enterDemo();
  assert(unavailable.root.innerHTML.includes('Tentar novamente')&&!unavailable.root.innerHTML.includes('page-loading')&&!unavailable.calls.includes('/api/demo/sandbox'),'Falha do servidor sem recuperação visual');
  const invalid = fixture({}, {...ready,'/api/demo/sandbox':{}});
  await invalid.app.enterDemo();
  assert(invalid.root.innerHTML.includes('Não foi possível abrir o sandbox')&&!invalid.app.state.sandbox,'Resposta inválida adotada');
  const cached = fixture({'cd.demoSandbox':'antigo'},{...ready,'/api/demo/personas':{httpStatus:410,mensagem:'Expirado'}});
  await cached.app.enterDemo();
  assert(cached.app.state.sandbox==='novo'&&cached.calls.filter(p=>p==='/api/demo/sandbox').length===1,'Sandbox expirado não foi substituído');
  // Um 410 antigo não deve ser reutilizado depois de o servidor criar outra sessão.
  const newClock = fixture({'cd.sandbox':'antigo','cd.mode':'sandbox','cd.page':'demo'},{
    ...ready, '/api/demo/relogio': options => options.headers['X-Sandbox']==='antigo' || options.cache!=='no-store' ? {httpStatus:410,mensagem:'Expirado'} : {adiantado_em_dias:0}
  });
  await newClock.app.loadSession();
  assert(newClock.app.state.sandbox==='novo'&&newClock.root.innerHTML.includes('Ambiente de demonstração')&&!newClock.root.innerHTML.includes('page-loading'),'Relógio da nova sessão reutilizou 410 antigo');
  const reusable = fixture({'cd.demoSandbox':'valido'},{...ready,'/api/demo/personas':demoPeople});
  await reusable.app.enterDemo();
  assert(reusable.app.state.sandbox==='valido'&&!reusable.calls.includes('/api/demo/sandbox'),'Sessão válida não foi reaproveitada');
  const isolated = fixture({'cd.demoSandbox':'vinculado','cd.sandbox':'vinculado','cd.role':'owner','cd.persona':'antonio','cd.accountEmail':'titular@cartorio.test',accounts:{'cd.accounts.v1':JSON.stringify({'titular@cartorio.test':{role:'owner',key:'antonio',workspace:'vinculado'}})}},ready);
  await isolated.app.enterDemo();
  assert(isolated.app.state.sandbox==='novo'&&isolated.calls.includes('/api/demo/sandbox')&&!isolated.requests.some(r=>r.headers['X-Sandbox']==='vinculado'),'Demonstração reutilizou ambiente de conta vinculada');
  const isolatedLogout = fixture({'cd.demoSandbox':'vinculado',accounts:{'cd.accounts.v1':JSON.stringify({'titular@cartorio.test':{role:'owner',key:'antonio',workspace:'vinculado'}})}},ready);
  await isolatedLogout.app.enterDemo();
  assert(isolatedLogout.app.state.sandbox==='novo','Logout permitiu reutilizar ambiente vinculado');
  const recurring = fixture({'cd.sandbox':'antigo','cd.mode':'sandbox','cd.page':'demo'},{...ready,'/api/demo/relogio':{httpStatus:410,mensagem:'Expirado'}});
  await recurring.app.loadSession();
  assert(!recurring.root.innerHTML.includes('page-loading')&&recurring.root.innerHTML.includes('Tentar novamente')&&recurring.calls.filter(p=>p==='/api/demo/sandbox').length===1,'410 repetido deixou carregamento infinito');
  const fresh = fixture({}, {'/api/portal/convites/aceitar':{role:'owner',key:'antonio'}});
  await fresh.app.loadSession();
  assert(fresh.root.innerHTML.includes('Proteja o futuro.'),'Página inicial não renderizou');
  assert(fresh.calls.length === 0,'Página pública depende da API');
  assert(fresh.footer[0].hidden && !fresh.footer[1].hidden,'Visibilidade do rodapé incorreta');
  await fresh.app.openLogin('owner');
  assert(fresh.root.innerHTML.includes('data-form="portalLogin"') && !fresh.root.innerHTML.includes('testLogin:'), 'Login público precisa iniciar pelo e-mail');
  assert(!fresh.app.renderLanding().includes('tourStart:'), 'Jornadas expostas fora do sandbox');
  const saved = fixture({'cd.sandbox':'teste','cd.persona':'pedro','cd.role':'citizen','cd.accountEmail':'pedro@cartorio.test',accounts:{'cd.accounts.v1':JSON.stringify({'pedro@cartorio.test':{role:'citizen',key:'pedro'}})}});
  await saved.app.loadSession();
  assert((saved.root.innerHTML.includes('Olá, Pedro')||saved.root.innerHTML.includes('Bem-vindo, Pedro')),'Sessão existente não renderizou: '+saved.root.innerHTML.slice(0,300));
  assert(saved.calls.includes('/api/demo/personas'),'Sessão não consultou personas');
  const people=[{chave:'luca',nome:'Luca',idade:16},{chave:'marco',idade:40},{chave:'chiara',idade:35}];
  const guards=['paolo','elena','bianchi'];
  const single=[{beneficiario:'luca',percentual:100,representante:'marco',canais:['email']}];
  assert(fresh.app.validateIndications(single,guards,people).length===1,'Indicação única falhou');
  let rejected=false;try{fresh.app.validateIndications([{...single[0],representante:null}],guards,people)}catch{rejected=true}assert(rejected,'Menor sem representante aceito');
  fresh.app.state.sandbox='teste';fresh.app.state.mode='sandbox';assert(fresh.app.renderLanding().includes('Início do sandbox'),'Início do sandbox incorreto');
  fresh.app.state.authView='register';assert(fresh.app.renderLogin().includes('Confirmar senha'),'Tela cadastro ausente');
  const identity = {nome:'Maria Exemplo',tipo_documento:'RG',documento:'RG12345',data_nascimento:'1990-01-01',jurisdicao:'A'};
  const account=await fresh.app.registerAccount('novo@cartorio.test','senha-de-teste','senha-de-teste','convite-individual',identity);
  assert(account.digest!=='senha-de-teste' && account.salt.length===32,'Credencial armazenada incorretamente');
  assert((await fresh.app.authenticateAccount('novo@cartorio.test','senha-de-teste','owner')).key==='antonio','Login falhou');
  for (const [password,role] of [['senha-incorreta','owner'],['senha-de-teste','citizen']]) {
    let denied=false;try{await fresh.app.authenticateAccount('novo@cartorio.test',password,role)}catch{denied=true}
    assert(denied,'Credenciais indevidas foram aceitas');
  }
  let duplicate=false;try{await fresh.app.registerAccount('novo@cartorio.test','senha-de-teste','senha-de-teste','convite-individual',identity)}catch{duplicate=true}
  assert(duplicate,'Cadastro duplicado aceito');

  const workspace='a'.repeat(32);
  const citizen={role:'citizen',key:'cidadao-portal',workspace};
  const free = fixture({}, {
    '/api/portal/cidadaos':citizen,
    '/api/demo/personas':[{chave:'cidadao-portal',nome:'Maria Exemplo',tipo:'cliente',idade:36,jurisdicao:'A'}],
    '/api/portal/convites/aceitar':options => JSON.parse(options.body).codigo === 'convite-valido' ? {role:'owner',key:'antonio',workspace:'b'.repeat(32)} : {httpStatus:403,mensagem:'Convite inválido'}
  });
  const freeEmail='livre@cartorio.test';
  let noDoc=false;try{await free.app.registerAccount(freeEmail,'senha-de-teste','senha-de-teste','')}catch{noDoc=true}
  assert(noDoc&&!free.calls.length,'Cadastro sem identidade foi aceito');
  const guest=await free.app.registerAccount(freeEmail,'senha-de-teste','senha-de-teste','',identity);
  assert(guest.role==='citizen' && guest.key==='cidadao-portal' && free.calls.includes('/api/portal/cidadaos'),'Cadastro sem convite não criou cidadão');
  assert((await free.app.authenticateAccount(freeEmail,'senha-de-teste')).role==='citizen','Login sem convite falhou');
  await free.app.finishPortalLogin(freeEmail,guest);
  assert(free.app.renderLanding().includes('Vincular convite recebido') && free.app.allowedPage('publicBeneficiary') && !free.app.allowedPage('owner') && !free.app.allowedPage('guardian') && free.app.allowedPage('myShares'),'Permissões do cidadão incorretas');
  let invalidInvite=false;try{await free.app.linkAccount(freeEmail,'invalido',identity)}catch{invalidInvite=true}
  assert(invalidInvite && (await free.app.authenticateAccount(freeEmail,'senha-de-teste')).role==='citizen','Convite inválido modificou a conta');
  const linked=await free.app.linkAccount(freeEmail,'convite-valido',identity);
  assert(linked.key==='antonio' && linked.role==='owner' && linked.digest===guest.digest,'Vínculo posterior não preservou as credenciais');
  assert((await free.app.authenticateAccount(freeEmail,'senha-de-teste')).key==='antonio','Login após vínculo falhou');
  let relink=false;try{await free.app.linkAccount(freeEmail,'convite-valido',identity)}catch{relink=true}
  assert(relink,'Conta vinculada pôde trocar de identidade');
  const restored=fixture({'cd.role':'unlinked','cd.accountEmail':'livre@cartorio.test','cd.page':'owner',accounts:{'cd.accounts.v1':JSON.stringify({[freeEmail]:{role:'unlinked',key:'',salt:guest.salt,digest:guest.digest}})}});
  await restored.app.loadSession();
  assert(restored.root.innerHTML.includes('Complete seu cadastro') && !restored.app.allowedPage('owner') && restored.calls.length===0,'Cadastro legado não solicitou identidade');
  const refused=fixture({}, {'/api/portal/convites/aceitar':{httpStatus:403,mensagem:'Convite inválido'},'/api/portal/cidadaos':citizen});
  let badRegister=false;try{await refused.app.registerAccount(freeEmail,'senha-de-teste','senha-de-teste','invalido',identity)}catch{badRegister=true}
  assert(badRegister,'Convite inválido foi ignorado no cadastro');
  await refused.app.registerAccount(freeEmail,'senha-de-teste','senha-de-teste','',identity);

  const offer={id:4,estado:'ABERTA',disponivel:true,sucessao:true,vendedor:'0xA',recebedor:'0xB',quantidade:3000,faixa:{piso_usd:9.50,referencia_usd:9.75,cotacao_tela_usd:10},historico:[{proposta_id:8,comprador:'0xC',preco_por_cota_usd:9.75,estado:'PENDENTE'}]};
  const personas=[{chave:'pedro',nome:'Pedro',tipo:'cliente'},{chave:'auditoria',nome:'Auditoria',tipo:'auditor'},{chave:'ana',nome:'Ana',tipo:'analista'},{chave:'sofia',nome:'Sofia',tipo:'cliente',carteira:{endereco:'0xB'}},{chave:'marco',nome:'Marco',tipo:'cliente'}];
  const apiData={
    '/api/caixa-de-entrada':[{corpo:'Use o código 6C-E8BE',canal:'email'}],
    '/api/mercado':{parametros:{cotacao_tela_usd:10,carencia_meses:24},ofertas:[offer,{...offer,id:5,estado:'LIQUIDADA'}]},
    '/api/mercado/minha-carteira':{endereco:'0xC',aprovada:false,livre:20,reservado_em_ofertas:0,dolares_usd:500,movimentos:[{ativo:'USD',tipo:'liquidacao',entrada:true,quantidade:123}]},
    '/api/titular/sucessao':{titular:'antonio',posicao:{cotas:5000,valor_usd:50000},historico:[],caso_ativo:{id:2,protocolo:'CD-2026-0002',estado:'ANALISE_HUMANA'},alerta_prova_de_vida:false,instrucao_congelada:true,pode_provar_vida:true,prova_de_vida_motivo:'caso_aberto'},
    '/api/quinhoes/7':{id:7,estado:'EXECUTADO',titular:'António Almeida',identidade_verificada:true,parecer:{resultado:'APROVA',itens:[{codigo:'evento_confirmado',status:'cumprido',mensagem:'Evento confirmado por dois guardiões'}]},execucao:{tipo:'venda_secundario',instante:'2027-01-05T12:00:00+00:00',detalhes:{cotas:3000,preco_por_cota_usd:9.75,bruto_venda_usd:29250,spread_usd:292.5,tarifa_usd:10,liquido_usd:28947.5,cotacao_tela_usd:10,desagio_percentual:2.5,comprador:'0x897a1234567890abcdef1234567890abcdef8750',movimento_id:12,oferta_id:4,referencia:'0x0396aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaacc60'}}},
    '/api/auditoria':[],
    '/api/auditoria/verificar':{integra:false,eventos:1,total_eventos:61,quebra_no_seq:2214,quebra_na_posicao:1},
    '/api/auditoria/invariantes':{ok:false,violacoes:['I8: cadeia de hash quebrada no evento 2214'],invariantes:{'1':'Um','8':'Oito','11':'Onze'}},
    '/api/auditoria/ancora':{ativa:false},
    '/api/meus-casos':[{id:3,protocolo:'CD-3',titular:'Giulia Moretti',estado:'REVOGADO',sou_parte:true,pode_contestar:false,prazo_contestacao:{aberto:false,ate:null,ate_brasilia:null},contestacao_alcance:{valor:'caso',fontes:['B']},instrucao_congelada_versao:2,contestacoes:[{id:7,estado:'ABERTA',alcance:'caso',minha:true,aberta_em:'2026-12-01T10:00:00+00:00'}]}],
    '/api/meus-quinhoes':[],
    '/api/demo/documentos':[],
    '/api/regras':[],
    '/api/demo/relogio':{},
    '/api/demo/roteiro':{jornadas:[{id:'sofia',titulo:'Sofia',familia:'Almeida',resumo:'Teste',passos:[{persona:'sofia',rota:'/api/acesso',descricao:'Entrar',espera:{status:200}}]}]},
    '/api/maquinas':{caso:[{de:'COMUNICADO',acao:'confirmar',para:['EM_PARTILHA']}]}
  };
  const f=fixture({},apiData);f.app.state.sandbox='teste';f.app.state.personas=personas;f.app.state.mode='sandbox';f.app.state.persona='pedro';
  const access=await f.app.renderAccess();assert(access.includes('minlength="6"')&&access.includes('-?[0-9A-Fa-f]{4}')&&access.includes('useCode:6C-E8BE'),'Código de acesso incompatível');
  const market=await f.app.renderMarket();assert(market.includes('Propor compra')&&market.includes('3.000 cotas')&&market.includes('Cancelar proposta')&&market.includes('Movimentos'),'Mercado incompleto');
  assert(f.app.renderOffer(offer,'0xB').includes('marketAccept:8'),'Aceite indisponível para recebedor');
  const owner=await f.app.renderOwner();assert(owner.includes('proofOfLife')&&owner.includes('CD-2026-0002'),'Prova de vida ausente no caso ativo');
  apiData['/api/titular/sucessao']={...apiData['/api/titular/sucessao'],pode_provar_vida:false,prova_de_vida_motivo:null};
  const executado=await f.app.renderOwner();assert(!executado.includes('proofOfLife')&&executado.includes('já foi executado'),'“Estou bem” aparece depois da execução');
  const share=await f.app.renderQuinhao(7);assert(share.includes('Resultado da execução')&&share.includes('Evento confirmado por dois guardiões')&&!share.includes('Escolha como receber'),'Resultado final incorreto');
  assert(share.includes('Você recebeu')&&share.includes('28.947,50')&&share.includes('0x897a…8750')&&share.includes('2,5%')&&!share.includes('Oferta id'),'Recibo da execução incompleto');
  const audit=await f.app.renderAudit();assert(audit.includes('Quebra no evento #2214')&&audit.includes('2/3')&&audit.includes('Violação: cadeia de hash quebrada')&&audit.includes('61'),'Auditoria não mostra a violação');
  const contest=await f.app.renderContest();assert(contest.includes('Contestação #7')&&!contest.includes('data-form="contest"')&&!contest.includes('até a API incluir'),'Contestação mostra formulário indevido');
  const recusa=f.app.refusalHtml({mensagem:'Bloqueado',regra:'condicoes_execucao',pendentes:['prazo_vencido']});assert(recusa.includes('Por que não deu')&&recusa.includes('Prazo de contestação vencido')&&!recusa.includes('prazo_vencido'),'Cartão de recusa cru');
  assert(f.app.validatePublicContact('1213213','1990-01-01')&&f.app.validatePublicContact('Maria Silva','222222-02-12')&&!f.app.validatePublicContact('Inês Duarte','1990-05-01'),'Validação do contato público');
  assert((await f.app.renderRules()).includes('loadCora'),'Cadastro Cora indisponível');
  const demo=await f.app.renderDemo();assert(demo.includes('tourNext:sofia')&&demo.includes('data-form="demoAccount"')&&demo.indexOf('demoAccount')<demo.indexOf('tourNext:sofia'),'Tour executável ausente');
  assert((await f.app.renderMachines()).includes('Em partilha'),'Máquinas não renderizadas');
  assert(!f.app.allowedPage('audit') && !f.app.allowedPage('owner') && !f.app.allowedPage('guardian'), 'Pedro recebeu serviços de outro perfil');
  const pedro = personas.find(p => p.chave === 'pedro');
  Object.assign(pedro, {tipo:'cliente', titular:true, guardiao:true});
  assert(['owner','guardian','inbox'].every(f.app.allowedPage), 'Papéis acumulados não aparecem');
  pedro.guardiao = false;
  assert(!f.app.allowedPage('guardian'), 'Guardião removido mantém o serviço');
  assert(saved.app.allowedPage('market')&&!saved.app.allowedPage('audit')&&!saved.app.allowedPage('owner'),'Permissão visual cidadão incorreta');
  const ownerRole = fixture({'cd.sandbox':'teste','cd.persona':'antonio','cd.role':'owner','cd.accountEmail':'titular@cartorio.test',accounts:{'cd.accounts.v1':JSON.stringify({'titular@cartorio.test':{role:'owner',key:'antonio'}})}});
  assert(ownerRole.app.allowedPage('market')&&ownerRole.app.allowedPage('owner')&&!ownerRole.app.allowedPage('audit'),'Titular perdeu serviços do cidadão ou ganhou acesso à equipe');
  assert(f.app.est('quinhao','EM_REVISAO')==='Em revisão por analista'&&f.app.rotulo('acoes','recusado:executar')==='Tentativa recusada: executar o quinhão'&&f.app.rotulo('canais','whatsapp')==='WhatsApp','Rótulo sem acento');
  return ['Inicialização e cliques concorrentes','Aquecimento do Render','Falha e resposta inválida','Reutilização e expiração','410 repetido sem carregamento infinito','Recibo da execução','Auditoria após adulteração','Contestação já registrada','Cartão “Por que não deu”','Validação do contato público','Estou bem após execução','Código de acesso','Mercado e propostas','Prova de vida','Resultado da execução e parecer','Cora','Tour guiado','Máquinas de estados','Persona da equipe','Marco e permissões de mercado','Rótulos','Cadastro e login','Rejeição de senha e perfil incorretos','E-mail duplicado','Beneficiário único','Representante obrigatório','Início sandbox','Cadastro','Página inicial sem API','Filtragem dos links','Entrada por perfil','Sessão existente restaurada','Cadastro identificado com API','Login sem convite','Permissões de cidadão','Convite inválido','Vínculo posterior','Sessão livre restaurada'];
}

const source = await readFile(new URL('../src/app.js', import.meta.url), 'utf8');
for (const result of await checkStartup(source)) console.log('OK:', result);
