import assert from 'node:assert/strict';
import { chromium } from 'playwright';
import { createRequire } from 'node:module';
import { writeFile } from 'node:fs/promises';
const require=createRequire(import.meta.url);
const axePath=require.resolve('axe-core/axe.min.js');
const a11y=[];
async function auditPage(page, id, step) {
  await page.addScriptTag({path:axePath});
  const result=await page.evaluate(()=>window.axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}}));
  if (result.violations.some(v=>v.id==='color-contrast')) {
    console.log('Contraste:', JSON.stringify(result.violations.filter(v=>v.id==='color-contrast').flatMap(v=>v.nodes.map(n=>({target:n.target,summary:n.failureSummary})))));
  }
  const overflow=await page.evaluate(()=>Math.max(0,document.documentElement.scrollWidth-document.documentElement.clientWidth));
  a11y.push({journey:id,step,overflow,violations:result.violations.map(v=>({id:v.id,impact:v.impact,description:v.description,nodes:v.nodes.map(n=>({target:n.target,summary:n.failureSummary}))}))});
}


const base = process.env.TEST_BASE_URL || 'http://127.0.0.1:8765';
const browser = await chromium.launch({headless:true});
const sandboxes = new Set();
const visible = l => l.waitFor({state:'visible',timeout:30000});
async function openSandboxFromHeader(page) {
  const toggle = page.locator('#menuToggle');
  if (await toggle.isVisible()) {
    const menu = page.locator('#mobileMenu');
    if ((await toggle.getAttribute('aria-expanded')) !== 'true') await toggle.click();
    assert.equal(await toggle.getAttribute('aria-expanded'), 'true');
    await visible(menu);
    await menu.getByRole('button', {name:'Acessar sandbox',exact:true}).click();
    assert.equal(await toggle.getAttribute('aria-expanded'), 'false');
    await menu.waitFor({state:'hidden'});
  } else {
    await page.locator('#sandboxEntry').click();
  }
  await visible(page.locator('#demoAccount'));
}

async function journey(id, viewport, total) {
  const context = await browser.newContext({viewport});
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror',e=>errors.push(e.message));
  page.on('dialog',d=>d.accept());
  const panel = page.locator('#tourPanel');
  const progress = n=>panel.locator('[role="progressbar"][aria-valuenow="'+n+'"]');
  const next = panel.locator('[data-action="tourNext:'+id+'"]');
  const check = async()=>{
    await page.locator('.page-loading').waitFor({state:'detached',timeout:30000});
    assert.equal(await page.getByRole('heading',{name:'Não foi possível carregar esta página'}).count(),0);
    assert.equal(await page.getByRole('heading',{name:'Não foi possível iniciar o portal'}).count(),0);
    assert.equal(await page.getByRole('heading',{name:'Esta tela não é deste perfil'}).count(),0);
    assert.deepEqual(errors,[]);
  };
  let n=1, choices=0, dossier=false;
  try {
    await page.goto(base);
    await visible(page.getByRole('button',{name:/Experimentar agora/}));
    await auditPage(page,id,'portal');
    await page.getByRole('button',{name:/Experimentar agora/}).click();
    const start=page.locator('[data-action="tourStart:'+id+'"], [data-action="tourNext:'+id+'"]').first();
    await visible(start);await start.click();
    await visible(progress(1));await check();
    await auditPage(page,id,1);
    assert.equal(Number(await progress(1).getAttribute('aria-valuemax')),total);
    const sb=await page.evaluate(()=>sessionStorage.getItem('cd.sandbox'));
    assert(sb&&!sandboxes.has(sb),'Sandbox não isolada');
    sandboxes.add(sb);
    for(n=2;n<=total;n++){
      await visible(next);await next.click();await visible(progress(n));await check();
      if(([7,10,12,18,24,total]).includes(n))await auditPage(page,id,n);
      if(id==='sofia'&&n===7){
        await page.reload();await visible(progress(n));await check();
        assert.equal(await page.evaluate(()=>sessionStorage.getItem('cd.sandbox')),sb);
      }
      if(await page.locator('.dossier').count())dossier=true;
      const form=page.locator('form[data-form="choice"]');
      if(await form.count()){
        const radios=form.locator('input[name="saida"]');
        assert(await radios.count()>0);
        const checked=form.locator('input[name="saida"]:checked');
        if(choices===0){
          assert.equal(await checked.count(),0,'Nenhuma saída deve ser pré-selecionada');
          assert.equal(await form.evaluate(f=>f.checkValidity()),false);
          if(id==='moretti'){assert.equal(await radios.count(),1);assert.equal(await radios.first().getAttribute('value'),'custodia_menor');}
        }
        choices++;
      }
      const review=page.getByRole('button',{name:'Rever escolha',exact:true});
      if(choices>0 && await review.count() && !(await form.count())){
        await review.click();await visible(form);await check();
        const checked=form.locator('input[name="saida"]:checked');
        assert.equal(await checked.count(),1,'Escolha registrada não restaurada');
        assert.equal(await checked.getAttribute('value'),id==='sofia'?'venda_secundario':'custodia_menor');
        choices++;
      }
    }
    await visible(panel.getByText('Jornada concluída.',{exact:true}));
    if(id!=='extras'){assert(choices>=2,'Escolha não verificada');assert(dossier,'Comprovante ausente');}
    console.log('Chromium: '+id+' — '+total+' etapas; sandbox isolada, sem erros de página');
  }catch(e){
    await page.screenshot({path:'frontend/tests/browser-failure.png',fullPage:true}).catch(()=>{});
    console.error('Jornada:',id,'passo:',n,await page.locator('#mainContent').innerText().catch(()=>''));
    throw e;
  }finally{await context.close();}
}
try {
  const portal = await browser.newContext({viewport:{width:390,height:844}});
  const page = await portal.newPage();
  await page.goto(base);
  await page.setViewportSize({width:1920,height:1080});
  await page.locator('#contrastToggle').click();
  await visible(page.locator('.portal-hero-art'));
  await auditPage(page,'portal','início em alto contraste');
  for (const [label, route] of [
    ['Acho que sou beneficiário','publicBeneficiary'],
    ['Ajuda e perguntas frequentes','faq'],
    ['Entrar na minha conta','login']
  ]) {
    await page.locator('.main-nav [data-page="services"]').click();
    await visible(page.locator('.public-catalog'));
    assert.equal(await page.locator('.public-catalog .service-list-item').count(), 8);
    const entries = page.locator('.public-catalog button, .content-column > .form-actions button');
    await entries.and(page.getByRole('button',{name:new RegExp(label)})).click();
    await page.waitForURL('**/#/'+route);
  }
  await page.locator('#contrastToggle').click();
  await page.setViewportSize({width:390,height:844});
  await openSandboxFromHeader(page);
  await page.getByRole('button',{name:'Consultar o guia das abas',exact:true}).click();
  assert.equal(await page.evaluate(()=>document.activeElement?.id), 'guiaAbas');
  await page.locator('#guiaAbas').getByText('Para o cidadão',{exact:true}).click();
  await visible(page.locator('#guiaAbas').getByRole('button',{name:'Abrir caso com código',exact:true}));
  await page.getByRole('button',{name:'Criar meu cenário',exact:true}).click();
  assert.equal(await page.evaluate(()=>document.activeElement?.id), 'cenarioLivre');
  await page.locator('#demoAccount').selectOption('antonio');
  await page.getByText('Convite para testar o cadastro',{exact:true}).click();
  await page.locator('[data-action="demoInvite"]').click();
  await visible(page.getByRole('button',{name:'Copiar código'}));
  const invitation = await page.locator('#inviteValue').inputValue();
  await page.locator('#exitPortal').click();
  await page.locator('#enterPortal').click();
  await page.getByRole('button',{name:'Criar conta',exact:true}).click();
  await page.locator('#loginEmail').fill('antonio@exemplo.ficticio');
  await page.locator('#loginPassword').fill('senha-de-teste');
  await page.locator('#confirmPassword').fill('senha-de-teste');
  const cadastro = page.locator('[data-form="portalRegister"]');
  await cadastro.locator('[name="nome"]').fill('António Almeida');
  await cadastro.locator('[name="tipo_documento"]').selectOption('RG');
  await cadastro.locator('[name="documento"]').fill('RG987654');
  await cadastro.locator('[name="data_nascimento"]').fill('1958-03-12');
  await cadastro.locator('[name="jurisdicao"]').selectOption('A');
  assert.equal(await page.locator('#invite').getAttribute('required'),null);
  await page.locator('[data-form="portalRegister"] button[type="submit"]').click();
  await visible(page.getByRole('heading',{name:'Bem-vindo, António Almeida',exact:true}));
  assert.equal(await page.locator('[data-action="enterArea:owner"]').count(),0);
  await page.reload();
  await visible(page.getByRole('heading',{name:'Bem-vindo, António Almeida',exact:true}));
  await page.goto(base+'/#/owner');
  await page.locator('.page-loading').waitFor({state:'detached'});
  assert.equal(await page.getByText('Sua sucessão hoje').count(),0);
  await page.goto(base+'/#/home');
  await visible(page.getByRole('heading',{name:'Bem-vindo, António Almeida',exact:true}));
  await page.locator('#exitPortal').click();
  await page.goto(base+'/#/services');
  await page.locator('.public-catalog [data-action="login:citizen:protocol"]').click();
  await page.locator('#loginEmail').fill('antonio@exemplo.ficticio');
  await page.locator('#loginPassword').fill('senha-de-teste');
  await page.locator('[data-form="portalLogin"] button[type="submit"]').click();
  await page.waitForURL('**/#/protocol');
  await visible(page.getByRole('heading',{name:'Acompanhar protocolo',exact:true}));
  await page.goto(base+'/#/home');
  await visible(page.getByRole('heading',{name:'Bem-vindo, António Almeida',exact:true}));
  const vinculo = page.locator('[data-form="portalLinkInvite"]');
  await vinculo.locator('[name="tipo_documento"]').selectOption('RG');
  await vinculo.locator('[name="documento"]').fill('RG987654');
  await vinculo.locator('[name="data_nascimento"]').fill('1958-03-12');
  await page.locator('#linkInvite').fill(invitation);
  await page.locator('[data-form="portalLinkInvite"] button[type="submit"]').click();
  await page.locator('[data-action="enterArea:owner"]').click();
  await visible(page.getByText('Sua sucessão hoje'));
  assert.match(await page.locator('.data-row').first().innerText(), /R\$/);
  await page.locator('#sideJump').selectOption('services');
  await visible(page.locator('.service-list-item[data-page="owner"]'));
  for (const id of ['access','inbox','myShares','reportDeath','protocol','publicBeneficiary','contest','market']) {
    await visible(page.locator('.service-list-item[data-page="'+id+'"]'));
  }
  await page.locator('.service-list-item[data-page="owner"]').click();
  await visible(page.getByText('Sua sucessão hoje'));
  const firstRow = page.locator('[data-beneficiary-row]').first().locator('[data-role=beneficiary]');
  await firstRow.locator('[data-action="replacePerson"]').click();
  await visible(firstRow.getByLabel('Nome completo'));
  await firstRow.getByLabel('Nome completo').fill('Maria Exemplo');
  await firstRow.getByLabel('Tipo de documento').selectOption('RG');
  await firstRow.getByLabel('Número do documento').fill('RG-123456');
  await firstRow.getByLabel('Data de nascimento').fill('1990-01-01');
  await firstRow.getByLabel('Jurisdição de residência').selectOption('A');
  await firstRow.getByRole('button',{name:'WhatsApp',exact:true}).click();
  await firstRow.getByLabel('Telefone com DDD').fill('+55 11 90000-0000');
  await firstRow.getByRole('button',{name:'E-mail',exact:true}).click();
  await firstRow.getByLabel('E-mail',{exact:true}).fill('maria@exemplo.test');
  assert.equal(await firstRow.getByLabel('Telefone com DDD').inputValue(),'+55 11 90000-0000');
  await page.getByRole('button',{name:'Salvar nova versão'}).click();
  await visible(page.locator('.data-row').filter({hasText:'Maria Exemplo'}).first());
  const portalId = await page.evaluate(()=>sessionStorage.getItem('cd.sandbox'));
  await page.locator('[data-form="ownerInvite"] button[type="submit"]').click();
  await visible(page.locator('#ownerInviteResult #inviteValue'));
  const beneficiaryInvite = await page.locator('#ownerInviteResult #inviteValue').inputValue();
  const beneficiaryContext = await browser.newContext({viewport:{width:390,height:844}});
  try {
    const beneficiaryPage = await beneficiaryContext.newPage();
    await beneficiaryPage.goto(base);
    await beneficiaryPage.locator('#enterPortal').click();
    await beneficiaryPage.getByRole('button',{name:'Criar conta',exact:true}).click();
    await beneficiaryPage.locator('#loginEmail').fill('maria@exemplo.test');
    await beneficiaryPage.locator('#loginPassword').fill('senha-de-teste');
    await beneficiaryPage.locator('#confirmPassword').fill('senha-de-teste');
    const cadastroBenef = beneficiaryPage.locator('[data-form="portalRegister"]');
    await cadastroBenef.locator('[name="nome"]').fill('Maria Exemplo');
    await cadastroBenef.locator('[name="tipo_documento"]').selectOption('RG');
    await cadastroBenef.locator('[name="documento"]').fill('RG-123456');
    await cadastroBenef.locator('[name="data_nascimento"]').fill('1990-01-01');
    await cadastroBenef.locator('[name="jurisdicao"]').selectOption('A');
    await beneficiaryPage.locator('#invite').fill(beneficiaryInvite);
    await beneficiaryPage.locator('[data-form="portalRegister"] button[type="submit"]').click();
    await visible(beneficiaryPage.locator('[data-action="enterArea:citizen"]'));
    assert.equal(await beneficiaryPage.evaluate(()=>sessionStorage.getItem('cd.sandbox')),portalId);
    await beneficiaryPage.reload();
    await visible(beneficiaryPage.locator('[data-action="enterArea:citizen"]'));
    await beneficiaryPage.locator('[data-action="enterArea:citizen"]').click();
    await visible(beneficiaryPage.locator('#portalAccount'));
    assert.match(await beneficiaryPage.locator('#portalAccount').innerText(),/Maria Exemplo/);
    await visible(beneficiaryPage.locator('[data-form="openOwner"]'));
    assert.equal(await beneficiaryPage.locator('[data-form="openOwner"] [name="cpf"]').count(),0);
    assert.equal(await beneficiaryPage.locator('[data-form="openOwner"] [name="documento"]').count(),0);
    await beneficiaryPage.locator('[data-form="openOwner"] [name="carteira"]').fill('0x'+'a'.repeat(40));
    await beneficiaryPage.locator('[data-form="openOwner"] button[type="submit"]').click();
    await visible(beneficiaryPage.getByText('Sua sucessão hoje'));
    assert.equal(await beneficiaryPage.evaluate(()=>sessionStorage.getItem('cd.sandbox')),portalId);
    await beneficiaryPage.reload();
    await visible(beneficiaryPage.getByText('Sua sucessão hoje'));
    await beneficiaryPage.locator('#sideJump').selectOption('services');
    await visible(beneficiaryPage.locator('.service-list-item[data-page="owner"]'));
    await visible(beneficiaryPage.locator('.service-list-item[data-page="myShares"]'));
  } finally { await beneficiaryContext.close(); }
  await openSandboxFromHeader(page);
  await visible(page.locator('#demoAccount'));
  assert.notEqual(await page.evaluate(()=>sessionStorage.getItem('cd.sandbox')),portalId,'O sandbox livre não pode reutilizar o ambiente da conta vinculada');
  assert.equal(await page.evaluate(()=>sessionStorage.getItem('cd.demoSandbox')),await page.evaluate(()=>sessionStorage.getItem('cd.sandbox')));
  const breadcrumb = page.getByRole('navigation',{name:'Caminho de navegação'});
  const current = breadcrumb.getByRole('link',{name:'Ambiente de demonstração'});
  assert.equal(await current.getAttribute('href'),'#/demo');
  const demoId = await page.evaluate(()=>sessionStorage.getItem('cd.sandbox'));
  await current.focus();
  await current.press('Enter');
  assert.equal(await page.evaluate(()=>document.activeElement.id),'pageTitle');
  await breadcrumb.getByRole('link',{name:'Início'}).click();
  await visible(page.getByRole('heading',{name:'Início do sandbox'}));
  await page.goBack();
  await visible(current);
  assert.equal(await page.evaluate(()=>sessionStorage.getItem('cd.sandbox')),demoId);
  await auditPage(page,'sandbox','entrada');
  await page.locator('#demoAccount').selectOption('pedro');
  await page.locator('[data-form="demoAccount"] button').click();
  await page.setViewportSize({width:1920,height:1080});
  await visible(page.locator('.service-list-item[data-page="myShares"]'));
  for (const route of ['owner','guardian','assessor','analyst','executor','cases']) {
    assert.equal(await page.locator('.side-panel [data-page="'+route+'"]').count(),0);
  }
  await page.locator('#contrastToggle').click();
  for (const [persona, route, title] of [
    ['carlos','assessor','Nenhuma busca ativa pendente'],
    ['ana','analyst','Nenhum caso aguardando análise'],
    ['eduardo','executor','Nenhum quinhão aguardando execução'],
    ['ana','cases','Nenhum caso registrado']
  ]) {
    await page.locator('#personaSelect').selectOption(persona);
    await page.locator('.side-panel [data-page="'+route+'"]').click();
    await visible(page.getByText(title,{exact:true}));
    assert.equal(await page.locator('.side-panel [aria-current="page"]').getAttribute('data-page'),route);
    await auditPage(page,'equipe',route);
  }
  const layout = await page.locator('.page-layout').boundingBox();
  assert(layout.width >= 1920 * .92);
  const activeLink = page.locator('.side-panel [aria-current="page"]');
  const darkSize = await activeLink.boundingBox();
  await page.locator('#contrastToggle').click();
  const lightSize = await activeLink.boundingBox();
  assert.equal(darkSize.height,lightSize.height);
  assert.equal(darkSize.width,lightSize.width);
  await page.setViewportSize({width:390,height:844});
  await page.locator('#sideJump').selectOption('machines');
  await visible(page.locator('.transition-table').first());
  await auditPage(page,'sandbox','transições');
  await page.locator('#exitPortal').click();
  await page.locator('[data-page="publicBeneficiary"].portal-link').click();
  await page.locator('#contrastToggle').click();
  await page.getByRole('button',{name:'Enviar contato'}).click();
  await visible(page.locator('#publicError'));
  await auditPage(page,'portal','erro em alto contraste');
  await page.locator('#enterPortal').click();
  await page.locator('#loginEmail').fill('antonio@exemplo.ficticio');
  await page.locator('#loginPassword').fill('senha-de-teste');
  await page.locator('[data-form="portalLogin"] button[type="submit"]').click();
  await visible(page.locator('[data-action="enterArea:owner"]'));
  assert.equal(await page.evaluate(()=>sessionStorage.getItem('cd.sandbox')),portalId);
  await portal.close();
  await journey('sofia',{width:390,height:844},29);
  await journey('moretti',{width:1280,height:800},18);
  await journey('extras',{width:390,height:844},11);
  assert.equal(sandboxes.size,3);
  const serious=a11y.flatMap(a=>a.violations.filter(v=>['critical','serious'].includes(v.impact)).map(v=>({journey:a.journey,step:a.step,id:v.id,nodes:v.nodes.map(n=>n.target)})));
  const overflowing=a11y.filter(a=>a.overflow>2).map(a=>({journey:a.journey,step:a.step,overflow:a.overflow}));
  console.log('Acessibilidade: '+a11y.length+' telas; '+serious.length+' violações sérias/críticas; '+overflowing.length+' telas com transbordamento horizontal.');
  assert.deepEqual({serious,overflowing},{serious:[],overflowing:[]});
}finally{
  await writeFile('frontend/tests/accessibility-report.json',JSON.stringify(a11y,null,2));
  await browser.close();
}
