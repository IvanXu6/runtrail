'use strict';
const $=s=>document.querySelector(s);
const bank=JSON.parse($('#data').textContent);
const e=s=>String(s??'').replace(/[&<>"']/g,k=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[k]));
const glyph={
 file:'M5 3h9l5 5v13H5z M14 3v6h5 M8 13h8m-8 4h6',
 folder:'M3 6a2 2 0 0 1 2-2h5l3 3h6a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z M3 10h18',
 open:'M4 19V6c0-1 1-2 2-2h5l3 3h5c1 0 2 1 2 2 M4 19l3-8h15l-3 8z',
 clock:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 7v6l3 1',
 docs:'M8 4h8v4H8z M8 6H5v15h14V6h-3 M9 12h6m-6 4h4',
 download:'M4 16v4h16v-4 M12 3v12l-5-5m5 5 5-5',
 match:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M8 12l3 3 5-6',
 different:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M8.5 10h7m-7 4h7M14 7l-4 10',
 unknown:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M9 9a3 3 0 1 1 4 3c-1 .5-1 1-1 2 M12 17h.01',
 info:'M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0 M12 11v5 M12 7.1v.1',
 records:'M3 7l9-4 9 4-9 4z M3 12l9 4 9-4 M3 17l9 4 9-4',
};
const icon=k=>`<svg class="symbol" viewBox="0 0 24 24" aria-hidden="true"><path d="${glyph[k]}"/></svg>`;
let en=false, docs=bank.records.slice(),current=0,data,basis,assessment,run,dirty=false;
const t=(zh,eng)=>en?eng:zh;
const msg=k=>bank.messages[k]?.[+en]||k;
const status=k=>bank.status[k]?.[+en]||k;
const action=k=>bank.actions[k]?.[+en]||k;
const overall=()=>assessment.overview?.[+en]||action(assessment.action);
const notice=()=>bank.scopeNotice[+en];
const byFolder=label=>assessment.byFolder?.find(v=>v.label===label);
const snapshotVersion=()=>data.version||'1.0.0';
const historical=()=>snapshotVersion()!==bank.version;
const verified=()=>historical()?!!(basis.checkedReport&&run&&basis.checkedReport.sha256===run.report.sha256&&
  !assessment.runIssues.includes('report_metadata')):!!assessment.verifiedReport;
const historyEntries=row=>row.caseHistory?Object.entries(bank.caseLabels).flatMap(([key,title])=>
  row.caseHistory[key].map(name=>[title[+en],name])):[];
const noHistory=()=>t('无法核实历史用例结果','Historical case results unverified');
function historyDetails(row){
  if(historical())return '';
  if(!row.caseHistory)return p(noHistory());
  return h3(t('今天问的用例 · 原报告','Requested cases · original XML')+' '+assessment.verifiedReport.name)+
    historyEntries(row).map(([title,name])=>fact(title,name,true)).join('');
}
function compactHistory(row){
  if(historical())return '';
  if(!row.caseHistory)return p(noHistory());
  const summary=Object.entries(bank.caseLabels).filter(([k])=>row.caseHistory[k].length)
     .map(([k,title])=>title[+en]+' '+row.caseHistory[k].length).join(' · ');
  return '<p class="subline">'+e(summary)+'</p>';
}
const ts=s=>String(s).slice(0,16).replace('T',' ')+' UTC';
const btn=(id,name,ico='',kind='')=>`<button id="${id}" class="${kind}">${ico?icon(ico):''}${name}</button>`;
const fileName=s=>`<code>${e(s)}</code>`;
const fact=(k,v,code=false)=>`<div class="fact"><span>${e(k)}</span>${code?fileName(v):'<span>'+e(v)+'</span>'}</div>`;
const facts=obj=>Object.entries(obj).map(([k,v])=>fact(k,v,true)).join('');
const h3=s=>'<h3>'+e(s)+'</h3>';
const p=s=>'<p>'+e(s)+'</p>';
const record=()=>docs[current];
const review=()=>record().review;
function problem(message=''){
  $('#problem').textContent=message;$('#problem').hidden=!message;
}
function modal(title,content){
  $('#dt').textContent=title;$('#content').innerHTML=content;
  $('#dialog').showModal();$('#dialog').scrollTop=0;$('#close').focus();
}
$('#close').onclick=()=>$('#dialog').close();
const reportState=()=>!run?t('没有测试记录','No receipt'):!basis.checkedReport?t('缺原报告','Original missing'):
  verified()?t('原报告指纹相符','Report hash matches'):t('报告不符','Different report');
function reportDetail(){
  if(!run)return how();
  const cases=verified()?Object.entries(run.report.cases):[];
  modal(t('测试时留下的记录','Recorded evidence'),
    h3(run.plan.title)+fact(t('开始','Started'),ts(run.started))+fact(t('结束','Ended'),ts(run.finished))+
    fact(t('运行编号','Run ID'),run.id,true)+fact(t('退出码 · 调用者提供','Reported exit code'),run.exit,true)+
    fact(t('命令记录 · 不会执行','Recorded command · inert'),run.plan.command,true)+
    (verified()?h3(t('原套件全部用例','All cases in the original suite'))+
      cases.map(([k,v])=>fact(v,k,true)).join('')+
      (!cases.length?p(t('报告里没有用例。','The report contains no test cases.')):'')+
      (run.report.warnings.length?p(run.report.warnings.join(', ')):''):p(noHistory()))+
    h3(reportState())+fact(t('原报告','JUnit XML'),run.report.name,true)+fact('SHA-256',run.report.sha256,true)+
    (basis.checkedReport?fact(t('核对的报告','Checked XML'),basis.checkedReport.name,true)+fact('SHA-256',basis.checkedReport.sha256,true):'')+
    fact(t('测试记录指纹','Receipt SHA-256'),basis.record.sha256,true)+
    h3(t('约定范围','Declared inputs'))+p(run.plan.inputs.join(' · '))+p(notice())+facts(run.plan.context)+
    (run.plan.unknown.length?p(t('未核实 · ','Unresolved · ')+run.plan.unknown.join(', ')):'')+
    (assessment.during.length?h3(t('测试前后的差异','During the run'))+assessment.during.map(v=>fact(v.kind,v.file,true)).join(''):'')+
    p(t('只核对了测试前和结束后两个时点。中途改动又还原、未列入的依赖与外部服务无法从记录中确认。','Only the two endpoints were observed. Transient changes and undeclared dependencies or services are unknown.')));
}
function how(){
  modal(t('用自己的目录','Check your own folders'),
    h3(t('手里只有聊天记录？','Only a chat message?'))+
    p(t('先找原始测试报告和当时的输入记录。只有报告或今天的文件，无法补回过去的文件指纹。可以从下一次测试开始留证。','Find the original XML and receipt. A report alone cannot recover historical file hashes. You can start capturing with your next run.'))+
    h3(t('已有 RunTrail 记录','With a RunTrail receipt'))+
    p(t('在工具目录运行下面的命令。将名称换成你的文件和目录。输出文件放在待核目录外。','Run in the tool directory. Replace names with your own paths and write outside the workspaces.'))+
    '<pre>python -B runtrail.py check --record test.run.json --report results.xml --plan now.json --at A left/payments --at B right/payments --out today.html</pre>'+
    p(t('打开 today.html，选定下一步并下载核对单。这里的「打开核对单」也能重开下载的 JSON 文件。','Open today.html and download a review after choosing a next step. Use Open review to reopen that JSON.'))+
    h3(t('第一次留记录','First capture'))+p(bank.capture[+en])+p(notice())+
    p(t('复制 examples/refund.plan.json，换成这次的命令、确切用例、相对文件范围和运行条件。先用 begin，再自行运行可信测试，最后用 seal 读新产生的 JUnit XML。完整命令见 README。','Adapt examples/refund.plan.json to your command, exact cases, paths and runtime. Use begin, run your trusted tests yourself, then seal the fresh JUnit XML. See README for exact commands.'))+
    p(t('记录只含文件指纹，不含源码。路径名、用例、命令和备注也可能敏感，分享前请检查。','Source bytes stay out of the review. Paths, cases, commands and notes may be sensitive. Inspect before sharing.')));
}
function detail(i){
  const r=assessment.rows[i],f=basis.folders[i],request=f.plan;
  const messages=[...r.errors,...r.gaps].filter(k=>verified()||!['nonzero_exit','suite_warning','not_all_passed'].includes(k))
    .map(k=>p(msg(k))).join('');
  const change=r.changes.map(v=>h3(v.file)+fact(t('测试时','Recorded'),v.old||'—',true)+fact(t('这份目录','Observed'),v.new||'—',true)).join('');
  const both=(name,x,y)=>fact(name,(x||'—')+' → '+(y||'—'),true);
  modal(r.label+' · '+r.folder,
    historyDetails(r)+h3(t('今天能否沿用 · ','Reuse today · ')+status(r.status))+(messages||p(t('当时记录的文件、用例和声明条件均相符。没有验证历史运行目录或未声明的状态。','Recorded files, cases and declared conditions match. The historical location and other state are unknown.')))+
    (f.detail?p(f.detail):'')+(f.snapshot?.missing?.length?p(f.snapshot.missing.join(', ')):'')+
    (r.contextDiff.length?h3(t('运行条件变化','Context changes'))+r.contextDiff.map(v=>both(v.name,v.was,v.now)).join(''):'')+
    (request?.unknown.length?p(t('仍需确认 · ','Unresolved · ')+request.unknown.join(', ')):'')+
    (r.errors.includes('command')?h3(t('要执行的测试变了','Command changed'))+both(t('命令记录','Command'),run.plan.command,request.command):'')+
    (historical()&&r.addedTests.length?h3(t('还要补测','New tests requested'))+r.addedTests.map(v=>p(v)).join(''):'')+
    (historical()&&r.droppedTests.length?h3(t('本次未要求','No longer requested'))+r.droppedTests.map(v=>p(v)).join(''):'')+
    (r.errors.includes('input_scope')?h3(t('范围不同，不能逐一认定增删','Scope changed. File additions and deletions are not inferred.'))+
    both(t('文件范围','Input scope'),run.plan.inputs.join(' · '),request.inputs.join(' · ')):'')+
    change+(request?h3(t('当前声明','Current request'))+facts(request.context)+fact(t('用例','Cases'),request.tests.join(' · '),true):'')+
    (f.snapshot?h3(t('目录文件 · SHA-256','Observed files · SHA-256'))+facts(f.snapshot.files):''));
}
function showFile(name){
  const entry=f=>f.snapshot===null?t('未读取','Not read'):f.snapshot.files[name]||t('未收录','Unlisted');
  modal(name,p(t('同一路径的 SHA-256 内容指纹。不同说明字节不一致。没有留存源码时无法还原原行。','SHA-256 of the bytes at this path. A mismatch cannot reconstruct the original line.'))+
    fact(t('测试前','Before'),run?.before[name]||'—',true)+fact(t('测试后','After'),run?.after[name]||'—',true)+
    basis.folders.map(f=>fact(f.label,entry(f),true)).join(''));
}
function hero(){
  const names=assessment.matching.map(e).join(' · '), rows=assessment.rows;
  const first=rows.find(r=>r.changes.length), unknown=assessment.runGaps;
  let title,desc=action(assessment.action);
  if(assessment.action==='review_requests'){
    title=t('按目录分别查看所问用例','Check each folder’s request');
  }else if(names){
    title=en?`<strong>${names}</strong> ${assessment.matching.length===1?'matches':'match'} the recorded conditions`:
      `<strong>${names}</strong> ${assessment.matching.length===1?'与测试记录相符':'都与测试记录相符'}`;
    if(first)desc=en?`${e(first.label)} differs at ${fileName(first.changes[0].file)}. Review the original report before continuing.`:
      `${e(first.label)} 的 ${fileName(first.changes[0].file)} 与记录不同。先核对原报告，再决定在哪份继续。`;
  }else if(unknown.includes('missing_receipt')){
    title=t('没有测试时的文件记录','No test-time file record');
  }else if(assessment.runIssues.includes('wrong_report')||assessment.runIssues.includes('report_metadata')){
    title=t('这份报告与测试记录对不上','This report differs from the receipt');
  }else if(assessment.action==='inspect_failures'){
    title=t('原报告里有失败用例','The original report contains failures');
  }else if(unknown.includes('missing_report')){
    title=t('缺少原始测试报告','The original report is missing');
    const f=rows.find(r=>r.fileMatch);
    if(f)desc=en?`${e(f.label)} has matching files. Supply the original JUnit XML to check the result.`:
      `${e(f.label)} 的文件相符。还需要原始 JUnit 报告，才能核对那次结果。`;
  }else if(assessment.action==='complete_evidence'&&Object.keys(assessment.toConfirm||{}).length){
    title=t('还缺核对所需的条件','Check the missing evidence');
  }else if(rows.every(r=>r.caseHistory&&r.caseHistory.passed.length===r.requestedTests.length&&r.caseHistory.otherFailures.length)){
    title=t('所问用例当时通过，原套件有其他失败','Requested cases passed. Other cases failed.');
  }else if(rows.some(r=>r.caseHistory?.absent.length)){
    title=t('原报告缺少这次要查的用例','Some requested cases are absent');
  }else if(rows.some(r=>r.caseHistory?.skipped.length||r.caseHistory?.unknown.length)){
    title=t('部分用例跳过或结果不明','Some cases were skipped or unresolved');
  }else if(rows.every(r=>r.errors.includes('scope'))){
    title=t('这次要查的用例范围变了','The requested test scope changed');
    desc=t('文件相同也不能补齐新用例。展开目录详情，查看要补测的内容。','Even matching files cannot cover a new request. Open folder details to see the additional tests.');
  }else if(assessment.rerunOptions?.length){
    title=t('这次需要按新条件重测','The new conditions require a rerun');
  }else if(assessment.runIssues.length||assessment.runGaps.length){
    title=t('这条记录不足以沿用','Do not carry this result forward');
    desc=e(msg([...assessment.runIssues,...assessment.runGaps][0]))+' · '+desc;
  }else title=rows.every(r=>r.status==='different')?t('没有符合要求的目录','No folder matches the request'):t('先补齐证据，再选目录','More evidence is needed');
  if(assessment.overview&&(!names||assessment.action==='review_requests'||rows.some(r=>r.fileMatch&&r.contextDiff.length)))desc=e(overall());
  $('#result').innerHTML=`<h1>${title}</h1><p>${desc}</p>`;
}

function fileMatrix(){
  if(!run)return '';
  const list=basis.folders.filter(f=>f.snapshot&&f.plan&&JSON.stringify(f.plan.inputs)===JSON.stringify(run.plan.inputs));
  if(!list.length)return '';
  const all=Array.from(new Set([...assessment.rows.flatMap(r=>r.changes.map(v=>v.file)),...Object.keys(run.before)]));
  const names=all.slice(0,5),use=list.slice(0,2);
  let table='';
  if(use.length===2){
    function cell(name,f){
      const h=f.snapshot.files[name],same=h===run.before[name];
      return `<span class="digest ${same?'match':'different'}" data-short="${e(f.label)} ">${icon(same?'match':'different')}${h?e(h.slice(0,9)):t('缺失','absent')}</span>`;
    }
    table=`<div class="file title"><span>${t('相对路径','Path')}</span>${use.map(f=>'<span>'+e(f.label)+'</span>').join('')}</div>`+
    names.map((name,i)=>{
      const highlight=use.some(f=>f.snapshot.files[name]!==run.before[name]);
      return `<button class="file ${highlight?'warnrow':''}" data-file="${i}"><code class="path">${e(name)}</code>${use.map(f=>cell(name,f)).join('')}</button>`;
    }).join('');
  }else table=names.map((name,i)=>`<button class="split" data-file="${i}">${fileName(name)}<span class="digest">${e((use[0].snapshot.files[name]||'—').slice(0,12))}</span></button>`).join('');
  return `<div class="pad">
    <div class="row"><h2>${t('与测试时的文件对照','Compared to the original files')}</h2><span class="meta">SHA-256</span></div>
    <div class="fileRows">${table}</div>
    <p class="byline">${all.length>5||list.length>2?t('节选。目录详情里有完整记录。','Excerpt. Full list in folder details.'):t('点文件名看完整指纹。这里只留了摘要，无法还原代码。','Choose a path to view full hashes. No code was retained.')}</p>
    </div>`;
}
function work(){
  const cases=run&&verified()?Object.values(run.report.cases):[];
  const info=run?[ts(run.finished),run.plan.context.variant, verified()?t('原套件通过 ','Original suite passes ')+cases.filter(v=>v==='passed').length+'/'+cases.length:null,assessment.verifiedReport?.name,reportState()].filter(Boolean).join(' · '):t('未提供测试时记录','No run record');
  const rows=assessment.rows.map((r,i)=>{
    const count=basis.folders[i].snapshot;
    let note=r.changes.length?e(r.changes[0].file)+(r.changes.length>1?t(' 等 ',' + ')+(r.changes.length-1):''):e(msg([...r.errors,...r.gaps][0])||t('用例、文件和声明条件相符','Cases, files and declared conditions agree'));
    if(!historical()&&!r.changes.length)note=e(msg([...r.errors,...r.gaps].find(k=>!['nonzero_exit','suite_warning','not_all_passed'].includes(k)))||
      (r.status==='match'?t('所列文件与条件相符','Recorded inputs and conditions match'):t('原套件未确认全过','Full suite pass unconfirmed')));
    if(r.fileMatch&&r.status!=='match')note=t('文件相同 · ','Files match · ')+note;
    if(r.changes.length&&r.gaps.length)note+=' · '+e(msg(r.gaps[0]));
    return `<div class="folder">
      <div class="fname">${icon('folder')}<div>${e(r.label)} <small>${e(r.folder)}${count?' · '+Object.keys(count.files).length+t(' 个文件',' files'):''}</small></div></div>
      <div class="statusInfo"><div class="status ${r.status}">${icon(r.status)}${status(r.status)}</div><p class="subline">${note}</p>${compactHistory(r)}</div>
      <button class="link" data-detail="${i}" aria-label="${e(r.label)} ${t('详情','details')}">${t('查看详情','Details')}</button></div>`;
  }).join('');
  $('#work').innerHTML=`<div class="pad row basis">
    <div class="group"><div class="stamp">${icon('docs')}</div>
     <div><h2>${e(run?.plan.title||t('缺少测试记录','No receipt'))}</h2><p class="byline">${e(info)}</p></div>
    </div>${btn('proof',t('查看记录','Evidence'),'','link')}</div>
    <div class="pad"><div class="row"><h2>${t('今天能否沿用','Can this copy use the result?')}</h2><span class="meta">${t('只读快照','Read-only snapshot')}</span></div><div class="folders">${rows}</div><p class="byline">${e(notice())}</p></div>
    ${fileMatrix()}`;
  $('#proof').onclick=reportDetail;
  document.querySelectorAll('[data-detail]').forEach(k=>k.onclick=()=>detail(+k.dataset.detail));
  const all=Array.from(new Set([...assessment.rows.flatMap(r=>r.changes.map(v=>v.file)),...Object.keys(run?.before||{})]));
  document.querySelectorAll('[data-file]').forEach(k=>k.onclick=()=>showFile(all[+k.dataset.file]));
}
function nextStep(){
  const selected=review().selected;
  if(selected===null)return t('可暂不选目录，将缺项和疑问一起交给下一位。','You can leave the choice open and pass on the gaps.');
  const step=byFolder(selected);
  if(step)return step.next[+en];
  const r=assessment.rows.find(k=>k.label===selected);
  if(r.status==='match')return t('先查原报告。只在所列用例与条件内参考这次记录。','Read the original report. Use this snapshot only within the listed scope.');
  if(r.status==='different')return t('这份不能沿用原结果。请先核对差异，再按当前要求重跑。','This folder differs. Check the differences and rerun the requested tests.');
  return action(assessment.action);
}
function shortAction(row){
  const kind=byFolder(row.label)?.action;
  if(kind==='recover_report')return t('先找原报告','Find report');
  if(kind==='recover_receipt')return t('先找记录','Find receipt');
  if(kind==='inspect_failures')return t('先查失败用例','Inspect failures');
  if(kind==='complete_evidence'||row.status==='unknown')return t('需补证据','Check evidence');
  return row.status==='match'?t('先看原报告','Inspect report'):t('核对后重跑','Rerun after review');
}
function refreshChoice(){
  const sel=review().selected,notMatch=sel!==null&&!assessment.matching.includes(sel);
  $('#next').textContent=nextStep();$('#next').className=notMatch?'alert':'';
  $('#clear').hidden=sel===null;$('#noteCount').textContent=review().note.length+' / 1000';
}
function panel(){
  const r=review();
  $('#review').innerHTML=`<div class="choiceHead"><h2>${t('接下来在哪份继续？','Where will you continue?')}</h2>
    ${btn('clear',t('清除','Clear'),'','link')}</div>
    <p class="byline">${t('只记录你的决定，不切换目录。','Record your choice without switching folders.')}</p>
    <div class="options" role="radiogroup" aria-label="${t('接手目录','Folder choice')}">
    ${assessment.rows.map((v,i)=>`<label class="option"><input type="radio" name="choose" value="${i}" ${v.label===r.selected?'checked':''}>
      <span><b>${e(v.label)} · ${e(v.folder)}</b><small class="${v.status}">${shortAction(v)}</small></span></label>`).join('')}</div>
    <p id="next" aria-live="polite"></p>
    <label class="meta" for="note">${t('交接备注','Handover note')}<span id="noteCount"></span></label>
    <textarea id="note" rows="3" maxlength="1000" placeholder="${t('还有什么要确认？','What still needs checking?')}"></textarea>
    ${btn('export',t('保存核对单','Save review'),'download','primary ts-button')}
    ${btn('handoff',t('导出交接说明','Export handover'),'file','export')}
    <p class="footnote" id="feedback" role="status">${t('JSON 可重开。交接说明为 Markdown，含文件名和备注。','JSON reopens here. Markdown includes file names and notes.')}</p>`;
  $('#note').value=r.note;refreshChoice();
  document.querySelectorAll('[name=choose]').forEach(k=>k.onchange=()=>{
    r.selected=assessment.rows[+k.value].label;dirty=true;refreshChoice();
  });
  $('#clear').onclick=()=>{
    r.selected=null;dirty=true;panel();document.querySelector('[name=choose]').focus();
  };
  $('#note').oninput=()=>{r.note=$('#note').value;dirty=true;refreshChoice()};
  $('#export').onclick=()=>download(false);$('#handoff').onclick=()=>download(true);
}
function plainMarkdown(){
  const heading=t('测试交接说明','Test handover');
  const lines=[data.demo?t('合成示例','Synthetic example'):'',t('核对快照','Checked')+' · '+basis.checkedAt,
    'RunTrail '+snapshotVersion()+(historical()?t(' · 旧版建议',' · Original advice'):''),
    t('整体建议','Overall')+' · '+overall(),
    t('人工选择','Operator choice')+' · '+(review().selected||t('尚未选择','Unassigned')),
    (review().selected?review().selected+' · ':'')+nextStep(),
    t('人工备注','Note')+' · '+(review().note||'—'),''];
  if(run)lines.push(run.plan.title,'Run '+run.id+' · '+run.finished,
    'JUnit '+run.report.name+' · SHA-256 '+run.report.sha256,reportState(),
    'Receipt SHA-256 '+basis.record.sha256,'Exit '+run.exit,
    ...(historical()&&verified()?[t('原套件用例','Original suite'),...Object.entries(run.report.cases).map(([k,v])=>k+' · '+v)]:
      assessment.verifiedReport?[t('用例出处 · ','Case evidence · ')+assessment.verifiedReport.name]:[noHistory()]),
    t('当时的输入','Inputs')+' · '+run.plan.inputs.join(', '),
    t('操作者声明的条件','Operator-supplied conditions')+' · '+JSON.stringify(run.plan.context),
    ...run.plan.unknown.map(v=>t('未核实 · ','Unresolved · ')+v),'');
  if(basis.checkedReport&&basis.checkedReport.sha256!==run?.report.sha256)
    lines.push(t('收到的报告','Supplied XML')+' · '+basis.checkedReport.name+' · SHA-256 '+basis.checkedReport.sha256,'');
  for(const [i,r] of assessment.rows.entries()){
    lines.push(r.label+' / '+r.folder+' · '+status(r.status));
    if(!historical()){
      for(const [title,name] of historyEntries(r))lines.push('  '+title+' · '+name);
      if(assessment.action==='review_requests')lines.push('  '+t('下一步 · ','Next · ')+byFolder(r.label).next[+en]);
    }
    for(const k of [...r.errors,...r.gaps]){
      if(!historical()&&['nonzero_exit','not_all_passed','suite_warning'].includes(k))continue;
      lines.push('  '+msg(k));
    }
    for(const c of r.changes)lines.push('  '+c.kind+' '+c.file+' '+(c.old||'—')+' → '+(c.new||'—'));
    for(const c of r.contextDiff)lines.push('  '+c.name+' '+(c.was||'—')+' → '+(c.now||'—'));
    if(historical()){
      for(const v of r.addedTests)lines.push('  + '+v);
      for(const v of r.droppedTests)lines.push('  - '+v);
    }
    if(basis.folders[i].plan?.unknown.length)lines.push('  ? '+basis.folders[i].plan.unknown.join(', '));
    lines.push('');
  }
  lines.push(notice(),t('快照不跟踪后续改动。未执行测试。','Snapshot only. Tests not run by this tool.'),'SHA-256 '+record().sha256);
  return '# '+heading+'\n\n'+lines.join('\n').replace(/\r\n?/g,'\n').split('\n').map(s=>'    '+s).join('\n')+'\n';
}
function download(markdown){
  const blob=new Blob([markdown?plainMarkdown():JSON.stringify(record(),null,2)+'\n'],
    {type:markdown?'text/markdown;charset=utf-8':'application/json'});
  const link=document.createElement('a');
  link.href=URL.createObjectURL(blob);
  link.download='runtrail-'+record().sha256.slice(0,10)+(markdown?'.md':'.review.json');
  document.body.append(link);link.click();link.remove();
  setTimeout(()=>URL.revokeObjectURL(link.href),25000);
  if(!markdown)dirty=false;
  $('#feedback').textContent=t('请在下载列表中确认 ','Check your downloads for ')+link.download;
}

function draw(){
  data=JSON.parse(record().payload);basis=data.basis;assessment=data.assessment;run=basis.record?.data;
  document.documentElement.lang=en?'en':'zh-CN';
  document.title=t('验在哪 · 核对测试','RunTrail · Check a run');
  $('#brandText').textContent=t('验在哪','Test records');
  $('#top').innerHTML=btn('lang',t('EN','中文'),'','soft')+
    btn('how','<span class="hideMobile">'+t('用自己的目录','Use my folders')+'</span>','info','soft')+
    btn('import',t('打开核对单','Open review'),'open');
  $('#how').setAttribute('aria-label',t('用自己的目录','Use my folders'));
  $('#how').onclick=how;$('#lang').onclick=()=>{en=!en;draw();$('#lang').focus()};
  $('#close').setAttribute('aria-label',t('关闭','Close'));
  $('#import').onclick=()=>$('#pick').click();
  const labels=[t('退款调试版','Refund'),t('改问发布版','Release'),t('缺原报告','No XML'),t('只问零元','One case')];
  $('#switches').innerHTML=`<span class="meta">${icon('records')}${data.demo?t('合成示例','Synthetic cases'):t('已存核对单','Saved review')}</span>`+
    (docs.length>1?`<div class="seg">${docs.map((_,i)=>`<button data-case="${i}" aria-pressed="${current===i}">${labels[i]}</button>`).join('')}</div>`:
      bank.records.length>1?btn('reset',t('回到示例','Examples'),'','link'):'')+
    `<span class="meta time">${icon('clock')}${t('快照','Snapshot')} · ${e(ts(basis.checkedAt))}</span>`;
  if($('#reset'))$('#reset').onclick=()=>{if(leave()){docs=bank.records.slice();current=0;dirty=false;problem();draw()}};
  document.querySelectorAll('[data-case]').forEach(el=>el.onclick=()=>{
    current=+el.dataset.case;problem();draw();document.querySelector('[data-case="'+current+'"]').focus();
  });
  hero();work();panel();
  $('#foot').innerHTML='<span>'+t('核对范围只含指定文件与声明条件。重开显示保存时的结果，目录有新改动请重新核对。','Only declared files and conditions were checked. Reopen shows a snapshot. Check again after changes.')+
    '</span><span>'+t('本地处理','Local only')+' · RunTrail '+e(bank.version)+(historical()?t(' · 保留 '+e(snapshotVersion())+' 原建议',' · Original '+e(snapshotVersion())+' advice'):'')+'</span>';
}
function leave(){
  return !dirty||confirm(t('备注或选择尚未下载，确定离开？','Continue without saving your review?'));
}
// Rebuild the per-case partition when reopening JSON, including a missing or mismatched XML.
function checkHistory(b,a,fail){
  const xml=b.checkedReport,prior=b.record?.data?.report;
  const equal=(x,y)=>JSON.stringify(x)===JSON.stringify(y);
  const ok=!!(xml&&prior&&['sha256','cases','warnings','bytes'].every(k=>equal(prior[k],xml[k])));
  if(ok?(!a.verifiedReport||a.verifiedReport.name!==xml.name||a.verifiedReport.sha256!==xml.sha256):a.verifiedReport!==null)fail();
  for(const [i,r] of a.rows.entries()){
    const tests=b.folders[i].plan?.tests||[];
    if(!equal(tests,r.requestedTests))fail();
    if(!ok||!tests.length){
      if(r.caseHistory!==null)fail();
      continue;
    }
    const requested=new Set(tests);
    for(const key of Object.keys(bank.caseLabels)){
      const names=key==='otherFailures'?Object.keys(xml.cases).filter(n=>!requested.has(n)&&xml.cases[n]==='failed'):
        tests.filter(n=>(Object.hasOwn(xml.cases,n)?xml.cases[n]:'absent')===key);
      if(!Array.isArray(r.caseHistory[key])||!equal(names.sort(),[...r.caseHistory[key]].sort()))fail();
    }
  }
}
async function validate(doc){
  const fail=()=>{throw Error('invalid')};
  if(doc?.format!=='runtrail/review-1'||typeof doc.payload!=='string'||typeof doc.sha256!=='string')fail();
  const hash=new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(doc.payload)));
  if(Array.from(hash,x=>x.toString(16).padStart(2,'0')).join('')!==doc.sha256)fail();
  const {basis:b,assessment:a,version}=JSON.parse(doc.payload);
  if(version!==undefined){
    if(!['1.0.1',bank.version].includes(version)||!Array.isArray(a.overview)||a.overview.length!==2||
       !Array.isArray(a.byFolder)||a.byFolder.length!==a.rows.length||
       !a.byFolder.every((s,i)=>s.label===a.rows[i].label&&Object.hasOwn(bank.actions,s.action)&&
          Array.isArray(s.next)&&s.next.length===2))fail();
  }
  if(!Array.isArray(a.rows)||!a.rows.length||a.rows.length>8||a.rows.length!==b.folders.length)fail();
  for(const [i,r] of a.rows.entries()){
    if(!['match','different','unknown'].includes(r.status)||!Array.isArray(r.changes)||typeof r.label!=='string'||
       r.label!==b.folders[i].label||r.folder!==b.folders[i].name||![...r.errors,...r.gaps].every(k=>Object.hasOwn(bank.messages,k)))fail();
    if(r.status!==(r.errors.length?'different':r.gaps.length?'unknown':'match'))fail();
    if(r.status==='match'&&(!b.checkedReport||b.checkedReport.sha256!==b.record?.data?.report?.sha256||!b.folders[i].snapshot))fail();
  }
  if(version===bank.version)checkHistory(b,a,fail);
  if(JSON.stringify(a.matching)!==JSON.stringify(a.rows.filter(r=>r.status==='match').map(r=>r.label)))fail();
  if(!Object.hasOwn(bank.actions,a.action)||typeof doc.review.note!=='string'||doc.review.note.length>1000||
     !(doc.review.selected===null||a.rows.some(r=>r.label===doc.review.selected)))fail();
}
$('#pick').onchange=async ev=>{
  const file=ev.target.files[0];ev.target.value='';
  if(!file||!leave())return;
  const previous=docs, pos=current, wasDirty=dirty;
  try{
    if(file.size>24*1024*1024)throw Error('size');
    const doc=JSON.parse(await file.text());await validate(doc);
    docs=[doc];current=0;dirty=false;draw();problem();$('#result').focus();
  }catch(err){
    docs=previous;current=pos;dirty=wasDirty;draw();
    problem(t('未替换核对单。请打开保存的核对单 JSON，勿选测试报告或普通记录。可用命令行 open 复核文件。','Review unchanged. Open the original review JSON, not a receipt or XML. Use the open command to verify it.'));
  }
};
window.addEventListener('beforeunload',ev=>{if(dirty){ev.preventDefault();ev.returnValue=true}});
(async()=>{
  try{
    await Promise.all(docs.map(validate));draw();window.__ready=true;
  }catch(error){
    problem(t('未能校验快照，请用新版 Chrome 或 Edge 打开原始文件。','Cannot verify this snapshot. Use current Chrome or Edge and the original file.'));
  }
})();
