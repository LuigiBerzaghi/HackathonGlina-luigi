// Testes de regressão de inicialização, com DOM e API simulados.
import { readFile } from 'node:fs/promises';
import { webcrypto } from 'node:crypto';

async function checkStartup(source) {
  const makeElement = (dataset = {}) => ({
    dataset, hidden: false, innerHTML: '', textContent: '',
    classList: { toggle() {}, add() {}, remove() {} },
    setAttribute() {}, removeAttribute() {}, addEventListener() {}, focus() {}, appendChild() {},
    querySelector() { return null; },
    querySelectorAll() { return [{dataset:{page:'owner'}},{dataset:{page:'faq'}}]; }
  });
  function fixture(saved = {}) {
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
    let calls = [];
    const fetch = async path => { calls.push(path); return {ok:true,text:async()=>JSON.stringify(path.endsWith('/personas')?[{chave:'pedro',nome:'Pedro',tipo:'cliente'}]:{})}; };
    const start = source.replace('  loadSession().catch(error => {','  return { loadSession, openLogin, render, state, validateIndications, beneficiaryRow, renderLanding, renderLogin, applyAccessibility, registerAccount, authenticateAccount };\n  loadSession().catch(error => {');
    if (start === source) throw Error('Test hook missing');
    const app = new Function('document','window','fetch','AbortController','setTimeout','clearTimeout','TextEncoder',start.replace('(() => {','return (() => {'))(doc,win,fetch,class {signal={};abort(){}},()=>1,()=>{},TextEncoder);
    return {app,root:els['#mainContent'],footer,calls};
  }
  function assert(ok, msg) { if (!ok) throw Error(msg); }
  const fresh = fixture();
  await fresh.app.loadSession();
  assert(fresh.root.innerHTML.includes('Proteja o futuro.'),'Página inicial não renderizou');
  assert(fresh.calls.length === 0,'Página pública depende da API');
  assert(fresh.footer[0].hidden && !fresh.footer[1].hidden,'Visibilidade do rodapé incorreta');
  await fresh.app.openLogin('owner');
  assert(fresh.root.innerHTML.includes('Identifique-se'),'Entrada de titular não renderizou');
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
  const account=await fresh.app.registerAccount('novo@cartorio.test','senha-de-teste','senha-de-teste','antonio','owner');
  assert(account.digest!=='senha-de-teste' && account.salt.length===32,'Credencial armazenada incorretamente');
  assert((await fresh.app.authenticateAccount('novo@cartorio.test','senha-de-teste','owner')).key==='antonio','Login falhou');
  for (const [password,role] of [['senha-incorreta','owner'],['senha-de-teste','citizen']]) {
    let denied=false;try{await fresh.app.authenticateAccount('novo@cartorio.test',password,role)}catch{denied=true}
    assert(denied,'Credenciais indevidas foram aceitas');
  }
  let duplicate=false;try{await fresh.app.registerAccount('novo@cartorio.test','senha-de-teste','senha-de-teste','antonio','owner')}catch{duplicate=true}
  assert(duplicate,'Cadastro duplicado aceito');
  return ['Cadastro e login','Rejeição de senha e perfil incorretos','E-mail duplicado','Beneficiário único','Representante obrigatório','Início sandbox','Cadastro','Página inicial sem API','Filtragem dos links','Entrada por perfil','Sessão existente restaurada'];
}

const source = await readFile(new URL('../src/app.js', import.meta.url), 'utf8');
for (const result of await checkStartup(source)) console.log('OK:', result);
