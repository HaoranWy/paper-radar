// Rules, editorial material and private reading state have separate data sources.
function createResearch({D,$,esc,url,notify,state,saved,resetFilters,render}){
 const {series,coverage,end}=D.insights;
 const panel=$('research-panel');
 const terms=new Map([...D.theory,...D.learning.emerging].map(x=>[x.id,x]));
 const termsFor=p=>[...(p.concepts||[]),...(p.emerging||[])].map(key=>terms.get(key)).filter(Boolean);
 const paper=id=>D.papers.find(p=>p.id===id)||D.references.find(p=>p.id===id);
 const examples=new Map(D.guides.flatMap(g=>g.pair.map(a=>[a.id,a])));
 const guided=p=>examples.has(p.id)&&p.abstract?.includes(examples.get(p.id).quote);
 const math=createMathematics({D,$,esc,url,terms,termLink,paper,resetFilters,render});
 const reader=createReader({D,esc,url,notify,termsFor,math,onChange:readingChanged,
  showTerm:id=>{location.hash='theory/'+id;window.scrollTo(0,0)}});
 const crosses=series.filter(s=>s.group==='交叉研究');
 const days={cross:90,evolution:90};
 const total=a=>a.reduce((s,x)=>s+x,0);
 const count=s=>total(s.days.slice(-days[state.view]));
 const day=i=>new Date(Date.parse(end)+(i-89)*86400000).toISOString().slice(0,10);
 const range=(a,b)=>day(a)+(a===b?'':' 至 '+day(b));
 let signal,term,bins=[],bin=null,readingTab='daily',ratio=false;
 let from='',to='';
 const learning=createLearning({D,$,esc,terms,termLink,paper,state,resetFilters,render,updatePanel});

 function route(view,key){
  panel.hidden=!['theory','reading','cross','evolution','math'].includes(view);
  if(view!=='math')math.leave();
  if(panel.hidden)return;
  if(view==='math')math.route(key);
  if(view==='theory'){learning.reset();term=terms.get(key)||learning.defaultTerm()}
  if(view==='cross'||view==='evolution'){
   const list=view==='cross'?crosses:series;
   signal=list.find(s=>s.key===key)||list[0];
   bin=null;
  }
  updatePanel();
 }
 function updatePanel(){
  if(state.view==='math')panel.innerHTML=math.view();
  if(state.view==='theory')panel.innerHTML=theoryView();
  if(state.view==='reading')panel.innerHTML=readingView();
  if(['cross','evolution'].includes(state.view)){
   if(!end){
    panel.innerHTML='<div class="rs-box">最近一周缺少精确到日的首发记录，已暂停趋势统计。下方仍可查阅历史论文。</div>';
    return;
   }
   const n=days[state.view];
   const size=n===7?1:n===30?2:6;
   bins=Array.from({length:n/size},(_,i)=>[90-n+i*size,90-n+(i+1)*size-1]);
   const span=bin===null?[90-n,89]:bins[bin];
   from=day(span[0]);to=day(span[1]);
   panel.innerHTML=timeline(n,size);
  }
 }
 function accepts(p){
  switch(state.view){
   case 'evolution':case 'cross':return !end||(p.first_date>=from&&p.first_date<=to&&p.signals?.includes(signal.key));
   case 'math':return math.accepts(p);
   case 'theory':return learning.termMatches(p,term);
   case 'reading':
    if(readingTab==='daily')return learning.matchDaily(p);
    if(readingTab==='guides')return guided(p);
    if(readingTab==='notes')return reader.hasNote(p.id);
    if(readingTab==='unread')return saved.has(p.id)&&!reader.isRead(p.id);
    return reader.isRead(p.id);
   default:return true;
  }
 }
 const tabs={daily:'每日导读',guides:'精选导读',unread:'收藏待读',notes:'有笔记',read:'已读'};
 function heading(){
  if(state.view==='math')return math.heading();
  if(state.view==='reading')return tabs[readingTab]+(readingTab==='daily'?' · '+learning.dateLabel():'');
  if(state.view==='theory')return term.name+learning.suffix();
  if(state.view==='cross'||state.view==='evolution')return end?signal.label+' · '+(from===to?from:from+' 至 '+to):'历史论文';
  return '';
 }
 function help(){
  if(state.view==='math')return math.help();
  if(state.view==='theory')return '匹配标题或摘要中的 '+term.terms.slice(0,3).join('、')+' 等术语。';
  if(state.view==='reading')return {daily:'打开中文导读查看研究线索，点击原句按钮可核对摘要。',guides:'打开精读可查看导读、原句与配对自测。',notes:'这里列出当前可检索的记录。上方笔记本也保留已离开检索范围的笔记。',unread:'点击星标加入待读，在精读页标为已读后移出此栏。',read:'在精读页可重新标为未读。'}[readingTab];
  if(state.view==='cross'||state.view==='evolution')return end?signal.description+' 统计日期取预印本和正式发表中更早的一天。':'';
  return '';
 }

 // The ratio is relative to all dated, searchable papers in the same bins.
 // Do not conflate weak coverage with an observed decline in share.
 function movement(s,n){
  const half=Math.floor(n/2), start=90-n;
  const left=coverage.slice(start,start+half),right=coverage.slice(-half);
  const a=total(s.days.slice(start,start+half)),b=total(s.days.slice(-half));
  const x=total(left),y=total(right);
  let name='样本少',color='';
  if([left,right].some(c=>c.filter(Boolean).length<Math.ceil(half/2)))name='覆盖有限';
  else if(a+b>=6){
   const before=a/x,after=b/y;
   if(after>before*1.25){name='升温';color='up'}
   else if(after<before*.8){name='降温';color='down'}
   else if(Math.min(before,after)>=.01){name='持续热门';color='up'}
   else name='平稳';
  }
  const pct=(hits,base)=>base?(100*hits/base).toFixed(2)+'%':'—';
  return {name,color,detail:'前 '+half+' 天占比 '+pct(a,x)+' → 后 '+half+' 天 '+pct(b,y),
   sample:'前段 '+a+' / '+x+' 篇，后段 '+b+' / '+y+' 篇'};

 }
 function buckets(s){
  return bins.map(([lo,hi])=>{
   const value=total(s.days.slice(lo,hi+1)),base=total(coverage.slice(lo,hi+1));
   return {value,base,y:ratio&&base?100*value/base:value,lo,hi};
  });
 }
 function chart(size){
  const values=buckets(signal),peak=Math.max(...values.map(x=>x.y));
  const top=peak||1;
  const fmt=v=>ratio?v.toFixed(v>0&&v<1?2:1)+'%':String(v);
  const bars=values.map(({value,base,y,lo,hi},i)=>{
   const label=range(lo,hi)+(base?' · '+value+' / '+base+' 篇，'+(100*value/base).toFixed(2)+'%':' · 暂无首发记录');
   return `<button data-bin="${i}" aria-pressed="${bin===i}" aria-label="${esc(label)}" title="${esc(label)}" ${!base?'disabled':''}>
    <i style="height:${100*y/top}%"><span>${base?fmt(y):'—'}</span></i>
    <small>${day(lo).slice(5).replace('-','/')}</small></button>`;
  }).join('');
  const tip=bin===null?'点击柱形筛选时间段，再次点击恢复整个周期。':range(...bins[bin])+' · '+values[bin].value+' 篇 · 再次点击恢复整个周期';
  return `<div class="rs-plot ${size>1?'rs-dense':''}" role="group" aria-label="${esc(signal.label)}，每 ${size} 天${ratio?'占比':'首发篇数'}">${bars}</div>
   <div class="rs-legend"><span>每柱 ${size} 天 · ${ratio?'占同期论文比例':'首发篇数'} · 最高 ${fmt(peak)} · 横轴为起始日</span><span id="bar-tip">${esc(tip)}</span></div>`;
 }
 function overview(n){
  const list=series.filter(s=>s.group!=='研究方向').map(s=>({s,m:movement(s,n)}));
  const groups=['升温','持续热门','降温'].map(label=>{
   const rows=list.filter(x=>x.m.name===label).sort((a,b)=>count(b.s)-count(a.s));
   return `<div><strong>${label}</strong>${rows.map(({s,m})=>`<button data-series="${s.key}" title="${m.detail}">${esc(s.label)} · ${count(s)}</button>`).join('')||'<span>暂无</span>'}</div>`;
  });
  return '<details class="rs-overview"><summary>按走势浏览专题</summary>'+groups.join('')+'</details>';
 }
 function timeline(n,size){
  const cross=state.view==='cross',status=movement(signal,n);
  const options=[...new Set(series.map(s=>s.group))].map(group=>
   `<optgroup label="${esc(group)}">${series.filter(s=>s.group===group).map(s=>
    `<option value="${s.key}" ${signal===s?'selected':''}>${esc(s.label)} · ${count(s)} 篇</option>`).join('')}</optgroup>`).join('');
  const selector=cross?'<strong>同一篇论文，两个方向</strong>':`<select id="series" aria-label="选择研究方向或专题">${options}</select>`;
  const chips=(cross?crosses:series.slice(0,3)).slice().sort((a,b)=>cross?count(b)-count(a):0).map(s=>{
   const m=movement(s,n);
   return `<button data-series="${s.key}" aria-pressed="${s===signal}" title="${esc(s.description+' '+m.detail)}">
    <span>${esc(s.label)}</span><b>${count(s)}</b> 篇 <small class="${m.color}">${m.name}</small></button>`;
  }).join('');
  const theoryLinks={
   'agent-information':['mutual-information','information-bottleneck'],'agent-games':['nash','no-regret'],
   'agent-uq':['uncertainty','calibration','conformal'],'multi-mechanism':['multi-agent','mechanism-design'],
   'evolution-stopping':['policy-improvement','optimal-stopping'],'llm-agent':['multi-agent','policy-improvement'],
   information:['entropy','mutual-information'],games:['nash','mechanism-design']
  };
  const links=theoryLinks[signal.key]||(terms.has(signal.key)?[signal.key]:[]);
  const related=links.map(termLink).join('');
  return `<div class="rs-top">${selector}
   <span>${range(90-n,89)} · UTC</span>
   <div class="rs-switch" role="group" aria-label="统计周期">${[7,30,90].map(d=>`<button data-window="${d}" aria-pressed="${d===n}">${d} 天</button>`).join('')}</div>
  </div>
  <div class="rs-grid ${cross?'rs-cross':''}">${chips}</div>
  <section class="rs-box">
   <div class="rs-top"><h2>${esc(signal.label)}</h2><strong>${count(signal)} 篇</strong>
    <span class="${status.color}" title="${status.sample}">${status.name} · ${status.detail}</span>
    <div class="rs-switch"><button data-unit="papers" aria-pressed="${!ratio}">篇数</button><button data-unit="ratio" aria-pressed="${ratio}">占比</button></div>
   </div>
   ${chart(size)}
   <div class="rs-related"><a href="#results" data-results>查看所选论文 ↓</a>${related}
    <a href="#${cross?'evolution/'+signal.key:'cross'}">${cross?'切换到趋势演化':'查看交叉研究'} ↗</a></div>
   ${cross?'':overview(n)}
   <details class="trend-help"><summary>范围与判定规则 · 仅统计本站可检索论文</summary>
    ${esc(signal.description)} 同篇在一个系列中只计算一次。统计首发日期，排除报告、博客和日期不详的记录。90 天内较早的记录可能因回填不足、网页条数上限而缺失。无首发记录的时间段显示短横线。<br>
    ${status.sample}。比较前后两段等长时间的篇数占比（7 天时各取 3 天，跳过中间一天）。任一段有首发记录的天数不足一半，或两段合计命中不足 6 篇，暂不判断走势。
    后段占比高于前段的 1.25 倍标升温，低于 0.8 倍标降温，其余在两段均达 1% 时标持续热门。来源变化也会改变占比。图表不随下方筛选变化。
   </details>
  </section>`;
 }

 function termLink(id){
  return `<a href="#theory/${id}">${esc(terms.get(id).name)} →</a>`;
 }
 const answers=new Map();
 function theoryView(){
  const menu=[...new Set(D.theory.map(t=>t.group))].map(group=>
   `<div><strong>${esc(group)}</strong>${D.theory.filter(t=>t.group===group).map(t=>
    `<a href="#theory/${t.id}" ${t===term?'aria-current="page"':''}>${esc(t.name)}</a>`).join('')}</div>`).join('');
  const t=term,q=t.quiz,selected=answers.get(t.id);
  const result=!q||selected===undefined?'':(selected===q.correct?'答对了。':'再想一想。')+q.explanation;
  return `${learning.overview()}<div class="rs-theory">
   <nav aria-label="理论学习目录">${learning.extras(t)}${menu}</nav>
   <section class="rs-box">
    ${t.kind?learning.extension(t):`<div class="rs-top"><h2>${esc(t.name)}</h2><span>${esc(t.english)}</span></div>
    <p class="rs-intro">${esc(t.intuition)}</p>
    <div class="rs-formula"><b>${esc(t.formula)}</b><p>${esc(t.definition)}</p></div>
    <h3>关键结论与条件</h3><p>${esc(t.theorem)}</p>
    <a class="rs-source" href="${esc(url(t.source.url))}" target="_blank" rel="noopener noreferrer">参考资料 · ${esc(t.source.title)} ↗</a>
    <h3>在 Agent 研究中怎么用</h3><p>${esc(t.agent)}</p>
    `}
    ${math.theoryLinks(t)}
    ${learning.connections(t)}
    ${q?`<div class="rs-quiz"><h3>小测 · ${esc(q.question)}</h3>
     ${q.choices.map((choice,i)=>`<button class="button" data-answer="${i}" aria-pressed="${i===selected}">${'ABC'[i]}　${esc(choice)}</button>`).join('')}
     <p id="quiz-feedback" role="status">${esc(result)}</p>
    </div>`:''}
   </section>
  </div>`;
 }

 function readingView(){
  const pairs=D.guides.filter(g=>g.pair.every(a=>paper(a.id)&&guided(paper(a.id))));
  const cards=pairs.map(g=>`<section class="rs-box">
   <small>${esc(g.name)} · ${esc(g.label)}</small><h3>${esc(g.lead)}</h3>
   ${g.pair.map((a,i)=>`<button class="rs-open" data-open="${esc(a.id)}">${'AB'[i]}　${esc(a.short)} ↗</button>`).join('')}
   </section>`).join('');
  const notes=reader.noted();
  const notebook=notes.map(n=>`<button class="rs-open" data-open="${esc(n.id)}">${esc(n.title)} ↗</button>`).join('');
  const intro=readingTab==='daily'?learning.daily():readingTab==='guides'?
   `<div class="rs-guides">${cards||'<p>当前样本暂无配对导读。可从论文卡片进入精读，标记和对照任意两篇。</p>'}</div>`:'';
  return `<div class="rs-switch learn-tabs" role="group" aria-label="阅读进度">${Object.entries(tabs).map(([id,label])=>
    `<button data-reading="${id}" aria-pressed="${readingTab===id}">${label}</button>`).join('')}</div>
   ${intro}
   <div class="rs-top rs-notes"><strong>我的笔记 · ${notes.length} 篇</strong><span>只保存在当前浏览器，清理数据前请导出。</span>
    <button class="button" data-notes ${notes.length?'':'disabled'}>导出 Markdown ↓</button>
   </div>
   ${notes.length?`<details class="rs-book"><summary>展开笔记本</summary>${notebook}</details>`:''}
   `;
 }
 function openLabel(p){
  return (guided(p)||p.digest?'中文导读':'精读')+(reader.hasNote(p.id)?' · 有笔记':'与笔记')+(reader.isRead(p.id)?' · 已读':'');
 }
 function actions(p){
  const pick=reader.selected().includes(p.id);
  return `<button data-open="${esc(p.id)}">${openLabel(p)}</button>
   <button data-pick="${esc(p.id)}" aria-pressed="${pick}">${pick?'移出对照':'+ 对照'}</button>`;
 }
 const bar=$('compare-bar');
 let picks='';
 function readingChanged(){
  const ids=reader.selected();
  if(picks===ids.join(','))return;
  picks=ids.join(',');
  bar.hidden=!ids.length;
  bar.innerHTML=ids.map((id,i)=>`<button data-pick="${esc(id)}" title="移出对照 · ${esc(paper(id).title)}">${'AB'[i]} · ${esc(paper(id).title)}</button>`).join('')+
   (ids.length===2?'<button data-compare>并排对照 →</button>':'<span>再选一篇即可对照</span>');
  for(const b of document.querySelectorAll('#papers [data-pick]')){
   const active=ids.includes(b.dataset.pick);
   b.textContent=active?'移出对照':'+ 对照';
   b.setAttribute('aria-pressed',String(active));
  }
 }
 $('reader-dialog').addEventListener('close',()=>{
  if(state.view==='reading'){updatePanel();render()}
  else for(const el of document.querySelectorAll('#papers [data-open]')){
   const p=paper(el.dataset.open);
   el.textContent=openLabel(p);
  }
 });
 $('also-topic').innerHTML='<option value="">不限附加方向</option>'+D.topics.map(t=>`<option value="${esc(t.id)}">${esc(t.label)}</option>`).join('');
 function clearResults(){
  resetFilters();
  if(state.view==='math'){math.route(state.detail);updatePanel()}
  if(state.view==='theory'){learning.reset();updatePanel()}
  if(['cross','evolution'].includes(state.view)){
   if(bin===null)days[state.view]=90;
   bin=null;updatePanel();
  }
  render();
 }
 function resetPrecision(){
  $('also-topic').value='';$('focus').value='';$('scope').value='any';
  $('include').value='';$('exclude').value='';
 }
 function searchFilter(){
  const focus=$('focus').value,scope=$('scope').value;
  const needle=$('search').value.trim().toLowerCase();
  const words=id=>$(id).value.toLowerCase().split(/[,，]/).map(t=>t.trim()).filter(Boolean);
  const include=words('include'),exclude=words('exclude');
  const extra=$('also-topic').value;
  const active=extra||focus||scope!=='any'||include.length||exclude.length;
  $('precision-badge').textContent=active?' · 已启用':'';
  if(active)$('precision').open=true;
  const rules={confidence:'同时出现语言模型和置信度或元认知词，排除只提到 confidence interval 的情况。',
   cmi:'匹配完整短语 conditional mutual information。',agent:'匹配 agent 或 agents，也可能包括博弈参与者。'};
  $('precision-help').textContent=(rules[focus]||'')+' 附加方向与下方主题取交集。快速定位查看标题和摘要。搜索、包含和排除条件使用所选范围。';
  if(!needle&&!active)return ()=>true;
  return p=>{
   if(extra&&!p.topics.includes(extra))return false;
   if(focus){
    const s=(p.title+'  '+p.abstract).replace(/[-‐‑–—]/g,' ');
    if(focus==='confidence'&&(!/\b(?:m?llms?|language models?)\b/i.test(s)||!/\b(?:confidence(?! +interval)|overconfiden\w*|underconfiden\w*|metacogniti\w*)\b/i.test(s)))return false;
    if(focus==='cmi'&&!/\bconditional mutual information\b/i.test(s))return false;
    if(focus==='agent'&&!/\bagents?\b/i.test(s))return false;
   }
   if(!needle&&!include.length&&!exclude.length)return true;
   const fields=scope==='title'?[p.title]:scope==='abstract'?[p.title,p.abstract]:
    [p.title,p.authors.join(' '),p.abstract,p.venue,...p.sources,...p.matched_terms];
   const s=fields.join('  ').toLowerCase();
   return s.includes(needle)&&include.every(t=>s.includes(t))&&!exclude.some(t=>s.includes(t));
  };
 }

 function changeSeries(key){
  const dest='#'+state.view+'/'+key;
  if(location.hash!==dest)location.hash=dest;
  else{bin=null;resetFilters();updatePanel();render()}
 }
 panel.addEventListener('change',event=>{
  if(event.target.id==='series')changeSeries(event.target.value);
 });
 function describeBar(event){
  const b=event.target.closest('[data-bin]');
  if(b)$('bar-tip').textContent=b.title;
 }
 panel.addEventListener('mouseover',describeBar);
 panel.addEventListener('focusin',describeBar);
 panel.addEventListener('click',event=>{
  const b=event.target.closest('button,a');
  if(!b)return;
  const d=b.dataset;
  if('results' in d){event.preventDefault();$('results').scrollIntoView();return}
  if('series' in d){changeSeries(d.series);return}
  if('answer' in d){
   answers.set(term.id,+d.answer);
   for(const choice of panel.querySelectorAll('[data-answer]'))choice.setAttribute('aria-pressed',String(choice===b));
   $('quiz-feedback').textContent=(+d.answer===term.quiz.correct?'答对了。':'再想一想。')+term.quiz.explanation;
   return;
  }
  if('window' in d){days[state.view]=+d.window;bin=null}
  else if('unit' in d){ratio=d.unit==='ratio';updatePanel();return}
  else if('bin' in d)bin=bin===+d.bin?null:+d.bin;
  else if('reading' in d)readingTab=d.reading;
  else return;
  resetFilters();updatePanel();render();
  if('bin' in d)panel.querySelector('[data-bin="'+d.bin+'"]').focus({preventScroll:true});
 });
 document.addEventListener('click',event=>{
  const b=event.target.closest('button');
  if(!b)return;
  const d=b.dataset;
  if('open' in d)reader.open(d.open);
  else if('pick' in d)reader.toggle(d.pick);
  else if('compare' in d)reader.compare();
  else if('notes' in d)reader.exportNotes();
 });
 return {route,accepts,heading,help,actions,searchFilter,resetPrecision,clearResults,
  card:p=>state.view==='math'?math.card(p):learning.card(p),refresh:()=>{reader.refresh();learning.refresh(term);if(state.view==='math')math.refresh()}};
}
