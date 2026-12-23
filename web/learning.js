// Collection dates and concept counts come from the build, not the device clock.
function createLearning({D,$,esc,terms,termLink,paper,state,resetFilters,render,updatePanel}){
 const L=D.learning, calendar=L.calendar;
 const stats=t=>L.activity[t.id]||{count:0,added:0,examples:[],related:[]};
 const recency=(a,b)=>stats(b).added-stats(a).added||
  (stats(b).latest||'').localeCompare(stats(a).latest||'')||stats(b).count-stats(a).count||a.id.localeCompare(b.id);
 const active=Array.from(terms.values()).filter(t=>stats(t).added).sort(recency);
 const first=calendar.find(d=>d.automatic);
 let date=first?.day||calendar[0]?.day||'',onlyNew=false,companion=null;
 const dateInfo=()=>calendar.find(d=>d.day===date);
 const dateLabel=()=>date||'全部日期';
 const topic=new Map(D.topics.map(t=>[t.id,t.label]));
 const defaultTerm=()=>active.find(t=>!t.kind)||active[0]||D.theory[0];
 const linked=(p,t)=>p.concepts?.includes(t.id)||p.emerging?.includes(t.id);
 function termMatches(p,t){
  return linked(p,t)&&(!onlyNew||p.seen_day===L.latest)&&
   (!companion||(linked(p,companion)&&p.seen_day>=L.recent&&p.seen_day<=L.latest));
 }
 function matchDaily(p){
  return !!p.digest&&(!date||p.seen_day===date);
 }
 function overview(){
  const latest=calendar[0];
  if(!latest)return '';
  const more=active.length>6?`<details><summary>其余 ${active.length-6} 个概念</summary><div class="learn-links">${active.slice(6).map(hotLink).join('')}</div></details>`:'';
  return `<section class="learn-current">
   <div><b>最近收录 · ${esc(latest.day)}</b>　${latest.papers} 篇中有 ${latest.linked} 篇命中 ${active.length} 个概念</div>
   <div class="learn-links">${active.slice(0,6).map(hotLink).join('')}${more}</div>
   <small>数字为当日首次收录的相关论文数，同一篇可关联多个概念。词表解释和论文中发现的候选术语分开标记。</small>
  </section>`;
 }
 function hotLink(t){
  return `<a href="#theory/${esc(t.id)}">${esc(t.name)} <b>+${stats(t).added}</b></a>`;
 }
 function extras(t){
  const dynamic=L.emerging.slice().sort(recency);
  if(!dynamic.length)return '';
  const groups=[['lexicon','扩展概念'],['candidate','候选术语']].map(([kind,label])=>{
   const entries=dynamic.filter(a=>a.kind===kind);
   return entries.length?`<optgroup label="${label}">${entries.map(a=>`<option value="${esc(a.id)}" ${t.id===a.id?'selected':''}>${esc(a.name)} · ${stats(a).count} 篇</option>`).join('')}</optgroup>`:'';
  }).join('');
  return `<div class="learn-picker"><label for="learn-term">从论文发现 · ${dynamic.length} 项</label>
   <select id="learn-term"><option value="">选择扩展概念或候选术语</option>${groups}</select></div>`;
 }
 function extension(t){
  const candidate=t.kind==='candidate';
  return `<div class="rs-top"><h2>${esc(t.name)}</h2><span>${esc(t.english)}</span><b>${candidate?'候选术语':'扩展概念'} · ${esc(t.group)}</b></div>
   <p class="rs-intro">${esc(t.intuition)}</p>
   <p class="learn-muted">${candidate?'规则在至少两篇不同论文中发现了这个短语。请通过原文核对其含义和适用条件。':'根据标题或摘要里的英文术语匹配，中文释义来自预设词表。'}</p>
   <div class="rs-formula"><strong>读原文时核对</strong><p>${esc(t.check)}</p></div>`;
 }
 // Show actual title and context, even when no rule can find a method or result.
 function context(p,t){
  const pieces=t.terms.map(s=>s.toLowerCase().split(/[^a-z0-9]+/).filter(Boolean)).filter(words=>words.length);
  for(const s of [p.title,p.abstract]){
   if(!s)continue;
   for(const words of pieces){
    const re=new RegExp('\\b'+words.join('[^a-z0-9]+')+'\\b','i');
    const found=s.match(re);
    if(!found)continue;
    const a=found.index,b=a+found[0].length;
    if(s===p.title)return '';
    return `<span>${a>48?'…':''}${esc(s.slice(Math.max(0,a-48),a))}<mark>${esc(found[0])}</mark>${esc(s.slice(b,b+68))}${s.length>b+68?'…':''}</span>`;
   }
  }
  return '';
 }
 function evidence(t){
  return stats(t).examples.map(id=>{
   const p=paper(id);
   if(!p)return '';
   return `<button data-open="${esc(id)}" class="learn-example"><small>${esc(p.seen_day||'日期不详')}　${p.digest?'中文导读':'看原文线索'} ↗</small>
    <b>${esc(p.title)}</b>${context(p,t)}</button>`;
  }).join('');
 }
 function connections(t){
  const a=stats(t);
  const near=a.related.filter(link=>terms.has(link.id)).map(link=>
   `<button data-near="${esc(link.id)}" aria-pressed="${companion?.id===link.id}">${esc(terms.get(link.id).name)} · ${link.count}</button>`).join('');
  const controls=a.added||near?`<div class="rs-switch"><button data-fresh="all" aria-pressed="${!onlyNew&&!companion}">全部 ${a.count}</button>${a.added?`<button data-fresh="day" aria-pressed="${onlyNew}">${L.latest.slice(5)} 新收录 ${a.added}</button>`:''}</div>`:'';
  return `<div class="learn-evidence"><div class="rs-top"><h3>最近收录的例子</h3>${controls}</div>
   <div id="learn-examples">${evidence(t)}</div>
   ${near?`<div class="learn-links"><small>近 30 天收录 · 点击查看共同出现的论文</small>${near}</div>`:''}
   <div class="rs-related">${(t.related||[]).map(termLink).join('')}<a href="#results" data-results>查看下方论文 ↓</a></div>
  </div>`;
 }

 function picks(){
  const row=dateInfo();
  if(!row)return '';
  return row.picks.map(id=>{
   const p=paper(id);
   if(!p?.digest)return '';
   return `<button class="learn-pick" data-open="${esc(id)}">
    <small>${esc(topic.get(p.topics[0])||'论文')} ↗</small>
    <b>${esc(p.digest.focus)}</b>
    <span>${esc(p.title)}</span></button>`;
  }).join('');
 }
 function daily(){
  const row=dateInfo(),n=row?.automatic??L.automatic;
  const note=row?`当天首次收录 ${row.papers} 篇论文，其中 ${row.linked} 篇匹配理论概念。`:'覆盖本站当前可检索论文。';
  const options=calendar.map(d=>`<option value="${d.day}" ${d.day===date?'selected':''}>${d.day} · ${d.automatic} 篇导读</option>`).join('');
  const fallback=L.as_of&&first&&first.day<L.as_of&&date===first.day?`<p class="learn-muted">${esc(L.as_of)} 暂无新增导读，当前展示最近有导读的收录日。</p>`:'';
  return `<div class="learn-daily">
    <div class="rs-top"><h2>自动导读 · ${n} 篇</h2>
     <label>首次收录日　<select id="learn-date"><option value="">全部日期 · ${L.automatic} 篇</option>${options}</select></label></div>
    <p>${note}仅在能定位到原文时生成，缺少摘要或证据不足的论文仍可在全部论文中阅读。</p>
    ${fallback}
    <div class="learn-picks" id="learn-picks">${picks()}</div>
    <small>${esc(L.timezone)} · 根据标题与摘要提取阅读线索，具体结论以论文为准。</small>
   </div>`;
 }
 function card(p){
  if(!p.digest||!['reading','theory'].includes(state.view))return '';
  const t=[...(p.concepts||[]),...(p.emerging||[])].slice(0,3).map(k=>terms.get(k)).filter(Boolean);
  return `<div class="learn-card"><button data-open="${esc(p.id)}">${esc(p.digest.focus)} · 查看导读 ↗</button>
   ${t.map(item=>termLink(item.id)).join('')}</div>`;
 }
 function refresh(t){
  const examples=$('learn-examples'),highlights=$('learn-picks');
  if(state.view==='theory'&&t&&examples)examples.innerHTML=evidence(t);
  if(state.view==='reading'&&highlights)highlights.innerHTML=picks();
 }
 const panel=$('research-panel');
 panel.addEventListener('change',event=>{
  const el=event.target;
  if(el.id==='learn-term'&&terms.has(el.value))location.hash='theory/'+el.value;
  if(el.id==='learn-date'){
   date=el.value;resetFilters();updatePanel();render();
  }
 });
 panel.addEventListener('click',event=>{
  const b=event.target.closest('[data-fresh],[data-near]');
  if(!b)return;
  onlyNew=b.dataset.fresh==='day';
  companion=b.dataset.near&&b.dataset.near!==companion?.id?terms.get(b.dataset.near):null;
  resetFilters();updatePanel();render();$('results').scrollIntoView();
 });
 return {defaultTerm,termMatches,matchDaily,overview,extras,extension,connections,daily,card,refresh,
  dateLabel,reset:()=>{onlyNew=false;companion=null},
  suffix:()=>companion?' × '+companion.name+' · 近 30 天收录':onlyNew?' · '+L.latest+' 新收录':' · 相关论文'};
}
