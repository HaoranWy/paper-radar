// Source text, editorial guides and the reader's own notes stay separate.
function createReader({D,esc,url,notify,termsFor,showTerm,onChange}){
 const dialog=document.createElement('dialog');
 dialog.id='reader-dialog';
 dialog.setAttribute('aria-labelledby','rd-title');
 document.body.append(dialog);
 const get=s=>dialog.querySelector(s);
 const paper=id=>D.papers.find(p=>p.id===id)||(D.references||[]).find(p=>p.id===id);
 const noteKey='paper-radar-note-v1:', readKey='paper-radar-read-v1';
 const notes=new Map(), picks=new Set(), guides=new Map();
 let read=new Set(), local=true, current=null, group=null, archive=null;
 for(const g of D.guides||[])for(const guide of g.pair)guides.set(guide.id,{guide,g});
 // One record per paper. A partial data load (or a second open tab) must
 // never replace the notebook with only the entries visible in this view.
 try{
  for(let i=0;i<localStorage.length;i++){
   const key=localStorage.key(i);
   if(!key?.startsWith(noteKey))continue;
   try{
    const item=JSON.parse(localStorage.getItem(key));
    if(item?.id===key.slice(noteKey.length)&&typeof item.note==='string'&&item.note.trim())notes.set(item.id,item);
   }catch{local=false}
  }
  read=new Set(JSON.parse(localStorage.getItem(readKey)||'[]'));
 }catch{local=false}

 function storageStatus(){
  const where=get('[data-rd-storage]');
  if(!where)return;
  where.textContent=local?'笔记自动保存到当前浏览器':'本地保存受限，关闭网页前请导出笔记';
  where.classList.toggle('rd-warn',!local);
 }
 function persist(key,value){
  try{
   if(value===undefined)localStorage.removeItem(key);
   else localStorage.setItem(key,JSON.stringify(value));
  }catch{local=false}
  storageStatus();
  onChange();
 }
 function saveNote(id,note){
  const p=paper(id)||notes.get(id)||archive;
  if(!p)return;
  if(note.trim())notes.set(id,{id,title:p.title,url:url(p.url),note});
  else notes.delete(id);
  persist(noteKey+id,notes.get(id));
 }
 function message(text){
  if(!dialog.open)return notify(text);
  const status=get('[data-rd-message]');
  status.textContent=text;
  clearTimeout(message.timer);
  message.timer=setTimeout(()=>status.textContent='',3500);
 }
 function noted(){return Array.from(notes.values())}
 function exportNotes(){
  if(!notes.size)return message('还没有笔记，写下想法后即可导出。');
  const lines=['# Paper Radar · 我的阅读笔记',''];
  for(const n of noted()){
   const title=String(n.title).replace(/\s+/g,' ').replace(/[\\`*_\[\]<>]/g,'\\$&');
   lines.push('## '+title,'');
   if(url(n.url))lines.push('[来源原文](<'+url(n.url)+'>)','');
   lines.push(n.note,'');
  }
  const a=document.createElement('a');
  a.href=URL.createObjectURL(new Blob([lines.join('\n')],{type:'text/markdown;charset=utf-8'}));
  a.download='Paper-Radar-Notes.md';
  (dialog.open?dialog:document.body).append(a);
  a.click();a.remove();
  setTimeout(()=>URL.revokeObjectURL(a.href),4000);
  message('已导出 '+notes.size+' 篇笔记');
 }
 function toggle(id){
  if(picks.has(id))picks.delete(id);
  else if(!paper(id))return;
  else if(picks.size===2)return message('已选两篇，请先移除一篇再加入。');
  else picks.add(id);
  refresh();onChange();
 }
 function matched(p){
  const item=guides.get(p?.id);
  return item?.guide.quote&&p.abstract?.includes(item.guide.quote)?item:null;
 }
 function isReady(g){return g.pair.every(a=>matched(paper(a.id)))}
 function refresh(){
  // Shard hydration can unlock a guided pair. Do not rebuild the active
  // textareas, selection, quiz response or scroll position.
  if(!dialog.open)return;
  for(const b of dialog.querySelectorAll('[data-rd-read]')){
   const active=read.has(b.dataset.rdRead);
   b.textContent=active?'已读 · 标为未读':'标为已读';
   b.setAttribute('aria-pressed',String(active));
  }
  for(const b of dialog.querySelectorAll('[data-rd-pick]')){
   const active=picks.has(b.dataset.rdPick);
   b.textContent=active?'移出对照':'加入对照';
   b.setAttribute('aria-pressed',String(active));
  }
  if(get('[data-rd-compare]'))get('[data-rd-compare]').hidden=picks.size!==2;
  if(get('[data-rd-pair]'))get('[data-rd-pair]').hidden=!isReady(group);
 }

 // These are search cues only. Never infer a finding from a missing match.
 const cues={
  method:/\b(?:we\s+(?:(?:also|further|then|first)\s+)?(?:propose|introduce|present|develop|design|construct|derive|use|formulate|implement|apply|define|train|build|devise|model|extend|formalize|study|analyze|investigate)|our (?:approach|method|framework|model|algorithm) (?:uses|relies|combines|learns|estimates|employs)|this (?:study|work|paper) (?:introduces|proposes|uses|presents|develops)|to this end|our key idea)\b|(?:我们|本文|本研究)(?:提出|构建|设计|采用|引入|使用|推导)/i,
  result:/\b(?:we\s+(?:(?:also|further|then|first)\s+)?(?:demonstrate|find|prove|observe|establish|show|obtain|report|achieve|confirm|identify)|(?:results?|experiments?|analysis|findings|evaluation|tests?) (?:show|demonstrate|indicate|suggest|reveal|confirm|establish|validate|support)s?|empirically|outperforms?|improves? (?:by|on|over|the|upon|across|accuracy|calibration|performance)|achieves?|leads? to|yields?|converges? to|reduces? (?:the|by)|convergence guarantee)\b|(?:实验|结果|分析)(?:显示|表明|证明)|(?:我们|本文)(?:发现|证明|观察到)/i
 };
 const hint='按标题和摘要中的提示词定位候选句，可能包含背景或他人工作，请结合原文核对。';
 function sentences(p,quote){
  const rows=[p.title], raw=p.abstract||'';
  for(const s of raw.split(/(?<=[.!?])(?=\s+[A-Z0-9\\])|(?<=[。！？])/)){
   if(!s.trim())continue;
   const prev=rows.length-1;
   if(prev&&/\b(?:Fig|Tab|Eq|e\.g|i\.e|et al|vs|Dr|Prof)\.$/i.test(rows[prev]))rows[prev]+=s;
   else rows.push(s);
  }
  if(quote&&!rows.slice(1).some(s=>s.includes(quote)))rows.splice(1,rows.length,raw);
  return rows.map(s=>({s,method:cues.method.test(s),result:cues.result.test(s)}));
 }
 function meta(p){
  const kind=p.document_type==='company_report'?'研究报告':p.document_type==='expert_blog'?'个人博客':
   ({preprint:'预印本',accepted:'已录用',published:'已发表'})[p.status]||'论文';
  const date=p.published_at?.slice(0,10)||(p.source_updated_at?'更新于 '+p.source_updated_at.slice(0,10):'');
  const names=p.authors||[];
  const author=names.slice(0,6).join(' · ')+(names.length>6?' 等':'');
  const links=[['来源原文',p.url],['PDF',p.pdf_url]].filter(x=>url(x[1])).map(([label,href])=>
   `<a href="${esc(url(href))}" target="_blank" rel="noopener noreferrer">${label} ↗</a>`).join(' ');
  return `<div class="rd-meta"><span>${esc([kind,p.venue||p.sources?.join(' / '),date].filter(Boolean).join(' · '))}</span>${links}</div>${author?`<div class="rd-muted">${esc(author)}</div>`:''}`;
 }
 function note(p,label='我的笔记'){
  return `<label class="rd-note">${esc(label)}<textarea data-rd-note="${esc(p.id)}" rows="4" placeholder="方法依赖哪些假设？哪些结论值得复核？">${esc(notes.get(p.id)?.note||'')}</textarea></label>`;
 }
 function glossary(p){
  const terms=termsFor(p);
  if(!terms.length)return '';
  return '<h3>文中术语</h3><p class="rd-muted">根据标题与摘要匹配，含义请结合本文语境判断。</p>'+terms.map(t=>
   `<details><summary>${esc(t.name)} ${esc(t.english)}</summary>
    <p>${esc(t.intuition||t.definition)}</p>${t.formula?`<code>${esc(t.formula)}</code>`:''}
    <button data-rd-term="${esc(t.id)}">在理论知识体系中查看 →</button></details>`).join('');
 }
 function guideView(a){
  return `<section data-rd-guide class="rd-panel">
   <b>中文导读 · ${esc(a.tag)}</b><h3>${esc(a.short)}</h3>
   <dl>${[['问题',a.question],['方法',a.method],['结果',a.result]].map(([k,v])=>`<dt>${k}</dt><dd>${esc(v)}</dd>`).join('')}</dl>
   <blockquote>${esc(a.quote)}</blockquote>
   <button data-rd-locate>定位摘要摘录 ↓</button>
   <details><summary>${esc(a.term)}</summary><p>${esc(a.definition)}</p></details>
   <p><b>读全文时核对</b>　${esc(a.check)}</p>
   <div data-rd-pair hidden><button data-rd-other>读另一篇 →</button> <button data-rd-quiz>对照与自测 →</button></div>
  </section>`;
 }
 function display(title,body){
  dialog.innerHTML=`<div class="rd-bar">
   <strong id="rd-title">${title}</strong>
   <span data-rd-storage></span><span data-rd-message role="status"></span>
   <button data-rd-export>导出全部笔记</button><button data-rd-close>关闭 ×</button>
  </div><div class="rd-content">${body}</div>`;
  if(!dialog.open)dialog.showModal();
  refresh();storageStatus();
  get('[data-rd-close]').focus({preventScroll:true});
  dialog.scrollTop=0;
 }
 function open(id){
  const p=paper(id), saved=notes.get(id);
  current=id;group=null;archive=p?null:saved;
  if(!p){
   if(!saved)return message('当前没有这条记录，请稍后重试。');
   return display('我的笔记',`<h2>${esc(saved.title)}</h2><p>当前列表尚无这篇文章，保留了上次记录的笔记和链接。</p>
    ${url(saved.url)?`<a href="${esc(url(saved.url))}" target="_blank" rel="noopener noreferrer">来源原文 ↗</a>`:''}${note(saved)}`);
  }
  const match=matched(p), a=match?.guide;
  group=match?.g;
  const rows=sentences(p,a?.quote);
  const formatted=rows.map(({s,method,result},i)=>{
   const text=i&&a?esc(s).replace(esc(a.quote),()=>`<mark data-rd-quote>${esc(a.quote)}</mark>`):esc(s);
   return `<span class="${method?'rd-method':''} ${result?'rd-result':''}">${text}</span>`;
  });
  const controls=[['method','找方法'],['result','找结果']].map(([key,label])=>
   `<button data-rd-cue="${key}" aria-pressed="false">${label} · ${rows.filter(r=>r[key]).length}</button>`).join('');
  display('阅读',`<div data-rd-text>${meta(p)}<h2>${formatted[0]}</h2>
   <div class="rd-actions"><button data-rd-read="${esc(id)}"></button><button data-rd-pick="${esc(id)}"></button>
    <button data-rd-compare hidden>对照已选两篇 →</button><button data-rd-write>写笔记 ↓</button></div>
   ${a?guideView(a):''}
   <div class="rd-actions"><h3>来源摘要</h3>${controls}</div>
   <p class="rd-muted" data-rd-hint role="status">${hint}</p>
   <div class="rd-abstract">${formatted.slice(1).join('')||'来源未提供摘要，可打开原文查看。'}</div>
   ${p.abstract_note?`<p class="rd-muted">${esc(p.abstract_note)}</p>`:''}</div>
   ${glossary(p)}${note(p)}`);
 }
 function cue(b){
  const key=b.getAttribute('aria-pressed')==='true'?'':b.dataset.rdCue;
  for(const btn of dialog.querySelectorAll('[data-rd-cue]'))btn.setAttribute('aria-pressed',String(key===btn.dataset.rdCue));
  get('[data-rd-text]').dataset.rdText=key;
  const n=key?dialog.querySelectorAll('.rd-'+key).length:0;
  get('[data-rd-hint]').textContent=!key?hint:n?'已标出 '+n+' 处。'+hint:'未找到对应提示词，请直接阅读原文。';
 }
 function quiz(g){
  return `<section class="rd-panel"><b>读完自测 · 单选</b><h3>${esc(g.quiz)}</h3>
   ${g.choices.map((c,i)=>`<button data-rd-answer="${i}" aria-pressed="false">${'ABC'[i]}　${esc(c)}</button>`).join('')}
   <p data-rd-feedback role="status"></p></section>`;
 }
 function compare(ids=[...picks]){
  if(ids.length!==2||!ids.every(paper))return message('请先选两篇文章。');
  // Preserve editorial order. Some guides explicitly reference the first paper.
  group=(D.guides||[]).find(g=>g.pair.every(a=>ids.includes(a.id))&&isReady(g));
  const pair=(group?group.pair.map(a=>a.id):ids).map(paper);
  const rows=pair.map(p=>sentences(p));
  function row(label,html){
   return `<div class="rd-row">${pair.map((p,i)=>`<div><b>${'AB'[i]}　${label}</b>${html(p,i)}</div>`).join('')}</div>`;
  }
  function candidates(key,i){
   const hits=rows[i].filter(r=>r[key]);
   if(!hits.length)return '<p class="rd-muted">未命中提示词，请查阅原文。</p>';
   const line=r=>`<p>${esc(r.s)}</p>`;
   return line(hits[0])+(hits.length>1?`<details><summary>另有 ${hits.length-1} 处</summary>${hits.slice(1).map(line).join('')}</details>`:'');
  }
  display('两篇对照',`
   ${group?`<h2>${esc(group.lead)}</h2><p>${esc(group.take)}</p>`:''}
   ${row('来源',p=>`<h3>${esc(p.title)}</h3>${meta(p)}
    <div class="rd-actions"><button data-rd-open="${esc(p.id)}">打开${matched(p)?'导读':'摘要'} →</button><button data-rd-read="${esc(p.id)}"></button></div>`)}
   ${group?row('导读',(p,i)=>{
    const a=group.pair[i];
    return `<p>${esc(a.focus)}</p><p>${esc(a.method)}</p><b>证据与条件</b><p>${esc(a.proof)}</p><blockquote>${esc(a.quote)}</blockquote>`;
   })+quiz(group):''}
   <p class="rd-muted">${hint}</p>
   ${row('方法候选句',(_,i)=>candidates('method',i))}
   ${row('结果候选句',(_,i)=>candidates('result',i))}
   ${row('笔记',(p,i)=>note(p,'AB'[i]+' · '+p.title))}`);
 }

 dialog.addEventListener('input',e=>{
  if(e.target.matches('[data-rd-note]'))saveNote(e.target.dataset.rdNote,e.target.value);
 });
 dialog.addEventListener('click',e=>{
  const b=e.target.closest('button');
  if(!b)return;
  const d=b.dataset;
  if('rdClose' in d)dialog.close();
  else if('rdExport' in d)exportNotes();
  else if('rdWrite' in d)get('[data-rd-note]').focus();
  else if('rdLocate' in d)get('[data-rd-quote]').scrollIntoView({block:'center'});
  else if('rdOther' in d)open(group.pair.find(a=>a.id!==current).id);
  else if('rdQuiz' in d)compare(group.pair.map(a=>a.id));
  else if('rdCompare' in d)compare();
  else if('rdOpen' in d)open(d.rdOpen);
  else if('rdPick' in d)toggle(d.rdPick);
  else if('rdCue' in d)cue(b);
  else if('rdTerm' in d){dialog.close();showTerm(d.rdTerm)}
  else if('rdRead' in d){
   if(read.has(d.rdRead))read.delete(d.rdRead);else read.add(d.rdRead);
   persist(readKey,[...read]);refresh();
  }else if('rdAnswer' in d){
   for(const btn of dialog.querySelectorAll('[data-rd-answer]'))btn.setAttribute('aria-pressed',String(btn===b));
   get('[data-rd-feedback]').textContent=(Number(d.rdAnswer)===group.correct?'答对了。':'再想一想。')+group.answer;
  }
 });
 return {open,toggle,compare:()=>compare(),selected:()=>[...picks],hasNote:id=>notes.has(id),isRead:id=>read.has(id),exportNotes,noted,refresh};
}
