(()=>{
'use strict';
/*__MODULES__*/
const D=window.PAPER_DATA, $=id=>document.getElementById(id);
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const url=s=>{try{let u=new URL(s);return ['https:','http:'].includes(u.protocol)?u.href:''}catch{return ''}};
const views={
 cross:['交叉热点','标题与摘要同时命中两组术语，可继续按关键词缩小范围。','交叉研究热点'],
 evolution:['趋势演化','点击图中的时间段，查看这段时间首发的论文。','研究趋势演化图'],
 theory:['理论体系','从新论文追踪理论概念，结合原文判断术语在论文中的作用。','理论知识体系'],
 math:['数学基础','从一个研究问题出发，读懂公式的条件与推导，再回到论文核对原文。','智能体研究的数学基础'],
 reading:['精读笔记','按首次收录日浏览中文导读。任选两篇加入对照，可并排阅读和记笔记。','精读与研究笔记'],
 all:['论文动态','先看与你的研究相关的，再看来源。'],
 reports:['公司研究报告','收录企业研究团队的技术报告、模型卡和研究解读。点击标题查看原文。','顶级公司的研究报告'],
 blogs:['大牛博客','来自研究者的个人博客，点击标题阅读作者原文。','顶级大牛的博客'],
 preprint:['最新预印本','快速发现新方向；未经同行评审的条目不作为正式录用证据。'],
 published:['已录用 / 已发表','由公开已录用会集或正式出版记录支持；文献类型不明时单独标注。'],
 strict:['严选对比方法','正式录用 / 发表 + 研究论文 + 有官方开源代码核验依据；不是复现成功保证。'],
 saved:['我的收藏','论文、报告与博客都可收藏，收藏仅保存在当前浏览器。','我的研究收藏']
};
const state={view:'',detail:'',topic:'',trend:null,limit:25};
const sectionOf=p=>p.document_type==='company_report'?'reports':p.document_type==='expert_blog'?'blogs':'all';
// Some company model cards carry an update date only. Keep the original date semantics for papers.
const articleDate=p=>p.published_at||(sectionOf(p)==='all'?'':p.source_updated_at)||'';
const tools=['cross','evolution','theory','reading','math'];
const sectionFor=view=>['reports','blogs','saved',...tools].includes(view)?view:'all';
const sections={all:[],reports:[],blogs:[],saved:D.papers};
for(const name of tools)sections[name]=name==='reading'?D.papers:sections.all;
for(const p of D.papers)sections[sectionOf(p)].push(p);
const filterIds=['search','source','period','date-field','sort','focus','also-topic','scope','include','exclude'];
const filtersBySection=new Map();
let saved;
try{saved=new Set(JSON.parse(localStorage.getItem('paper-radar-saved-v1')||'[]'))}catch{saved=new Set()}
const preview=D.meta.mode==='preview';
const formal=p=>sectionOf(p)==='all'&&['published','accepted'].includes(p.status);
const strict=p=>formal(p)&&p.document_type==='research_article'&&p.code_status==='verified';
function dateLabel(s){
 if(!s)return '未提供';
 if(/^\d{4}$/.test(s))return s+'（仅年）';
 if(/^\d{4}-\d{2}$/.test(s))return s+'（仅年月）';
 return String(s).slice(0,10);
}
function timeLabel(s){
 if(!s)return '尚未成功抓取';
 if(s.length<=10)return dateLabel(s);
 const d=new Date(s);if(isNaN(d))return s;
 try{return new Intl.DateTimeFormat('zh-CN',{timeZone:D.meta.timezone,month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',hour12:false}).format(d)}catch{return String(s).slice(0,16)}
}
function timestamp(s){if(!s)return 0;const t=Date.parse(s);return Number.isNaN(t)?0:t}
function notify(message){$('toast').textContent=message;$('toast').style.display='block';clearTimeout(notify.timer);notify.timer=setTimeout(()=>$('toast').style.display='none',2600)}
function storeSaved(){try{localStorage.setItem('paper-radar-saved-v1',JSON.stringify([...saved]))}catch{notify('浏览器不允许持久保存；当前会话仍可收藏。')}}
function badge(text,kind=''){return `<span class="badge ${esc(kind)}">${esc(text)}</span>`}
function compactVenue(p){
 let v=p.venue||p.sources.join(' / '), y=(p.published_at||'').slice(0,4);
 for(const [pattern,name] of [[/international conference on machine learning/i,'ICML'],[/neural information processing/i,'NeurIPS'],[/computational linguistics/i,'ACL'],[/artificial intelligence and statistics/i,'AISTATS']]){
  if(pattern.test(v))return name+(y?' '+y:'');
 }
 return v.length>85?v.slice(0,82)+'…':v;
}
function renderSources(section){
 const items=sections[section];
 const options=(type,names)=>[...new Set(names)].sort().map(name=>{
  const label=type==='family'&&['Nature','Science'].includes(name)?name+' 系列':name;
  return `<option value="${type}:${esc(name)}">${esc(label)}</option>`;
 }).join('');
 const familyOptions=!['reports','blogs'].includes(section)?options('family',items.flatMap(p=>p.families)):'';
 const sourceOptions=options('source',items.flatMap(p=>p.sources));
 const label=section==='reports'?'全部公司':section==='blogs'?'全部博主':'全部来源';
 $('source').innerHTML=`<option value="">${label}</option>`+
  (familyOptions?`<optgroup label="来源系列">${familyOptions}</optgroup>`:'')+
  (sourceOptions?`<optgroup label="具体来源">${sourceOptions}</optgroup>`:'');
}
const research=createResearch({D,$,esc,url,notify,state,saved,resetFilters,render});
function activateView(){
 const [hash,detail='']=location.hash.slice(1).split('/');
 const view=Object.prototype.hasOwnProperty.call(views,hash)?hash:'all';
 if(view===state.view&&detail===state.detail)return;
 state.trend=null;
 const section=sectionFor(view), previous=sectionFor(state.view);
 // A paper-only source or a publication-date filter should never hide a new section.
 if(!state.view||section!==previous||tools.includes(view)){
  if(state.view){
   const values=Object.fromEntries(filterIds.map(id=>[id,$(id).value]));
   filtersBySection.set(previous,{...values,topic:state.topic});
  }
  const byDate=section==='reports'||section==='blogs';
  const filters=(!tools.includes(view)&&filtersBySection.get(section))||{topic:'',search:'',source:'',period:'all',focus:'','also-topic':'',scope:'any',include:'',exclude:'',
   'date-field':byDate?'published_at':'record_changed_at',sort:byDate?'published':['theory','reading','math'].includes(view)?'seen':'relevance'};
  renderSources(section);
  const paperOnly=sections[section]===sections.all;
  $('date-field').querySelector('[value="published_at"]').textContent=paperOnly?'按发表日期':'按发布 / 更新';
  $('sort').querySelector('[value="published"]').textContent=paperOnly?'发表时间优先':'发布 / 更新优先';
  state.topic=filters.topic;
  for(const id of filterIds)$(id).value=filters[id];
 }
 state.view=view;
 state.detail=detail;
 state.limit=25;
 document.querySelector('.stats').hidden=tools.includes(view);
 $('subtitle').textContent=tools.includes(view)?views[view][1]:D.meta.subtitle;
 research.route(view,detail);
 render();
}
function selectedPapers(){
 const matches=research.searchFilter(), source=$('source').value;
 const days=$('period').value, dateField=$('date-field').value;
 const trendIds=state.trend&&new Set(state.trend.ids);
 let rows=sections[sectionFor(state.view)].filter(p=>{
  if(state.view==='preprint'&&p.status!=='preprint')return false;
  if(state.view==='published'&&!formal(p))return false;
  if(state.view==='strict'&&!strict(p))return false;
  if(state.view==='saved'&&!saved.has(p.id))return false;
  if(trendIds&&!trendIds.has(p.id))return false;
  if(!research.accepts(p))return false;
  if(state.topic&&!p.topics.includes(state.topic))return false;
  if(source){let [type,...parts]=source.split(':');let value=parts.join(':');if(!(type==='family'?p.families:p.sources).includes(value))return false}
  if(!matches(p))return false;
  if(days!=='all'){
   const d=dateField==='published_at'?articleDate(p):p[dateField];
   // Unknown day precision must not silently masquerade as a specific recent day.
   if(!d||d.length<10)return false;
   let t=timestamp(d), now=Date.now();
   if(!t||t<now-Number(days)*86400000||t>now+86400000)return false;
  }
  return true;
 });
 const sort=$('sort').value;
 rows.sort((a,b)=>sort==='seen'?timestamp(b.first_seen_at)-timestamp(a.first_seen_at)||b.score-a.score:sort==='new'?timestamp(b.record_changed_at)-timestamp(a.record_changed_at):sort==='published'?timestamp(articleDate(b))-timestamp(articleDate(a)):(b.score-a.score||timestamp(b.record_changed_at)-timestamp(a.record_changed_at)));
 return rows;
}
function renderCard(p){
 const section=sectionOf(p), article=section!=='all';
 const kind=section==='reports'?'研究报告':section==='blogs'?'个人博客':'论文';
 const saveText=saved.has(p.id)?'取消收藏':'收藏'+kind;
 const status=article?kind:p.status==='preprint'?'预印本':p.status==='accepted'?'已录用':'已发表';
 const statusClass=article?p.document_type:p.status==='preprint'?'preprint':'formal';
 const code=p.code_status==='verified'?badge('官方代码有核验依据','verified'):p.code_links.length?badge('代码链接待核验'):'';
 const linkLabel=section==='reports'?'阅读报告':section==='blogs'?'阅读博客':'来源原文';
 const links=[[linkLabel+' ↗',p.url],['PDF ↗',p.pdf_url],['代码 ↗',p.code_links[0]],['核验依据 ↗',p.code_evidence]].filter(x=>url(x[1]));
 const shortAbstract=p.abstract.length>240?p.abstract.slice(0,240)+'…':p.abstract;
 const abstract=p.abstract.length>240?`<div>${esc(shortAbstract)}</div><details><summary>展开来源摘要</summary><div class="abstract-full">${esc(p.abstract)}</div><small>${esc(p.abstract_note)}</small></details>`:
  `<div>${esc(shortAbstract||'来源未提供摘要，可打开原文查看。')}</div>${p.abstract_note&&preview?`<small>${esc(p.abstract_note)}</small>`:''}`;
 const authors=p.authors.slice(0,6).join(' · ')+(p.authors.length>6?' · 等':'');
 const venue=compactVenue(p);
 const dateTitle=article?(p.published_at?'发布于':p.source_updated_at?'更新于':'发布日期'):p.status==='preprint'?'预印本提交':'来源发表日期';
 const matched=p.matched_terms.length>0;
 const score=matched||!article?`<span class="score" title="关键词匹配分，不代表质量、创新性或统计概率">匹配分 ${Number(p.score)||0}</span>`:'';
 return `<article class="paper" data-id="${esc(p.id)}">
  <button class="save ${saved.has(p.id)?'saved':''}" data-save="${esc(p.id)}" aria-label="${saveText}" aria-pressed="${saved.has(p.id)}" title="${saveText}">${saved.has(p.id)?'★':'☆'}</button>
  <div class="paper-head">${badge(venue)}${badge(status,statusClass)}${p.document_type==='unspecified'?badge('文献类型待确认'):''}${p.document_type==='review'?badge('综述'):''}${code}${score}</div>
  <h3>${url(p.url)?`<a href="${esc(url(p.url))}" target="_blank" rel="noopener noreferrer">${esc(p.title)}</a>`:esc(p.title)}</h3>
  ${authors&&authors!==venue?`<div class="authors">${esc(authors)}</div>`:''}
  ${p.abstract||!article?`<div class="abstract">${abstract}</div>`:''}
  ${matched?`<div class="match"><strong>相关线索</strong><span>${esc(p.matched_terms.slice(0,7).join(' / '))}${p.matched_terms.length>7?'…':''}</span></div>`:''}
  ${research.card(p)}
  <div class="paper-bottom"><div class="paper-meta"><span>${dateTitle} ${esc(dateLabel(articleDate(p)))}</span><span>${preview?'样例收录':'首次收录'} ${esc(dateLabel(p.seen_day||p.first_seen_at))}</span>${p.preprint_at&&formal(p)?`<span>预印本首发 ${esc(dateLabel(p.preprint_at))}</span>`:''}</div><div class="paper-links">${research.actions(p)}${links.map(([name,link])=>`<a href="${esc(url(link))}" target="_blank" rel="noopener noreferrer">${name}</a>`).join('')}</div></div>
 </article>`;
}
function renderStats(){
 const section=sectionFor(state.view), items=sections[section];
 const setStat=(id,title,value,hint)=>{
  const node=$('stat-'+id);
  node.previousElementSibling.textContent=title;
  node.textContent=value;
  node.nextElementSibling.textContent=hint;
 };
 if(section==='reports'||section==='blogs'){
  const names=new Set(items.flatMap(p=>p.sources));
  const now=Date.now();
  const recent=items.filter(p=>{
   const date=articleDate(p), t=timestamp(date);
   return date.length>=10&&t>=now-30*86400000&&t<=now;
  });
  setStat('total',section==='reports'?'研究报告':'博客文章',D.counts[section],'当前网页中可检索的记录');
  setStat('new','近 30 天发布或更新',items.length===D.counts[section]?recent.length:'—','缺少发布日期时采用更新日期');
  setStat('published',section==='reports'?'研究机构':'博客作者',items.length===D.counts[section]?names.size:'—','按当前收录来源统计');
  setStat('code','已收藏',items.filter(p=>saved.has(p.id)).length,'当前分类下的收藏');
 }else if(section==='saved'){
  const count=rows=>rows.filter(p=>saved.has(p.id)).length;
  setStat('total','全部收藏',count(items),'当前网页可查看的收藏');
  setStat('new','论文',count(sections.all),'含预印本和正式发表的论文');
  setStat('published','研究报告',count(sections.reports),'来自企业官方研究团队');
  setStat('code','博客文章',count(sections.blogs),'来自研究者个人博客');
 }else{
  setStat('total','相关论文总量',D.counts.all,'当前网页中可检索的论文');
  setStat('new','最近一次新收录',preview?'—':D.meta.last_run.added??'—','含论文、报告与博客');
  setStat('published','已录用 / 已发表',D.counts.published,'以官方会集或出版记录为依据');
  setStat('code','官方代码有核验依据',D.counts.code,'不等于已验证可复现');
 }
}
let trendWindow=D.trends[0], expanded=false;
function renderTrends(){
 $('trends').hidden=state.view!=='all';
 if($('trends').hidden)return;
 if(!trendWindow){
  $('trend-grid').textContent=preview?'离线样例不统计近期热点。':'最近一周缺少精确到日的论文，暂不计算热点。';
  $('expand-trends').hidden=true;
  document.querySelector('.trend-range').hidden=true;
  return;
 }
 const {days,start,end,groups}=trendWindow;
 $('trend-date').textContent=start+' 至 '+end+' · 点击查看论文';
 document.querySelectorAll('[data-days]').forEach(b=>b.setAttribute('aria-pressed',String(+b.dataset.days===days)));
 $('expand-trends').hidden=!groups.some(g=>g.rows.length>3);
 $('expand-trends').textContent=expanded?'收起 ↑':'展开全部 ↓';
 $('expand-trends').setAttribute('aria-expanded',String(expanded));
 $('trend-grid').innerHTML=groups.map((group,i)=>{
  const rows=(expanded?group.rows:group.rows.slice(0,3)).map((row,j)=>{
   const n=row.ids.length,delta=n-row.previous;
   const change=delta>0?'+'+delta:delta===0?'持平':String(delta);
   const hint=`本期 ${n} 篇，上期 ${row.previous} 篇，较上期 ${change}`;
   return `<button class="trend-row" data-group="${i}" data-row="${j}" aria-pressed="${state.trend===row}" title="${hint}" aria-label="${esc(row.label)}，${hint}">
    <span class="trend-label">${esc(row.label)}<i style="width:${100*n/group.rows[0].ids.length}%"></i></span>
    <b>${n}</b><span class="${delta>0?'gain':delta<0?'loss':''}">${change}</span></button>`;
  }).join('');
  return `<section><header><h3>${esc(group.name)}</h3><span>篇数</span><span>较上期</span></header>
   ${rows||'<p>本期暂无至少两篇的专题</p>'}</section>`;
 }).join('');
}
function resetFilters(){
 state.topic='';state.trend=null;state.limit=25;
 $('search').value='';$('source').value='';$('period').value='all';
 research.resetPrecision();
}
$('trend-grid').onclick=event=>{
 const b=event.target.closest('[data-row]');if(!b)return;
 const row=trendWindow.groups[b.dataset.group].rows[b.dataset.row];
 resetFilters();
 state.trend=row;
 $('sort').value='published';
 render();
 $('results').scrollIntoView();
};
document.querySelectorAll('[data-days]').forEach(b=>b.onclick=()=>{
 if(!trendWindow||+b.dataset.days===trendWindow.days)return;
 trendWindow=D.trends.find(w=>w.days===+b.dataset.days);
 state.trend=null;state.limit=25;
 render();
});
$('expand-trends').onclick=()=>{expanded=!expanded;renderTrends()};
$('reset-trend').onclick=()=>{state.trend=null;state.limit=25;render()};

// Fetch a few independent parts at a time. A failed part never hides the initial cards.
const complete=()=>D.papers.length===D.meta.displayed;
async function loadParts(parts){
 if(!parts.length)return;
 const queue=parts.slice(), failed=[];
 $('load-status').hidden=false;
 $('retry').hidden=true;
 $('export').disabled=true;
 function progress(){
  $('load-message').textContent=`正在载入全部记录，已载入 ${D.papers.length} / ${D.meta.displayed} 条。当前仅检索已载入内容。`;
 }
 function refresh(){
  research.refresh();
  const source=$('source').value;
  renderSources(sectionFor(state.view));
  $('source').value=source;
  const opened=[...document.querySelectorAll('#papers details[open]')].map(node=>node.closest('article').dataset.id);
  render();
  for(const node of document.querySelectorAll('#papers details')){
   if(opened.includes(node.closest('article').dataset.id))node.open=true;
  }
 }
 let pending;
 async function worker(){
  while(queue.length){
   const part=queue.shift();
   const controller=new AbortController();
   const timeout=setTimeout(()=>controller.abort(),45000);
   try{
    const response=await fetch('parts/'+part.name,{signal:controller.signal});
    if(!response.ok)throw Error('HTTP '+response.status);
    const rows=await response.json();
    if(!Array.isArray(rows)||rows.length!==part.count)throw Error('Incomplete data');
    D.papers.push(...rows);
    for(const p of rows)sections[sectionOf(p)].push(p);
    progress();
    if(!pending)pending=setTimeout(()=>{pending=null;refresh()},1200);
   }catch(error){
    failed.push(part);
   }finally{clearTimeout(timeout)}
  }
 }
 progress();
 await Promise.all([worker(),worker(),worker()]);
 clearTimeout(pending);
 $('load-status').hidden=complete();
 $('export').disabled=!complete();
 if(failed.length){
  $('load-message').textContent=location.protocol==='file:'?'本地文件仅展示首批内容。请通过 HTTP 服务打开完整站点。':
   `部分数据未载入，当前可检索 ${D.papers.length} / ${D.meta.displayed} 条记录。`;
  $('retry').hidden=location.protocol==='file:';
  $('retry').onclick=()=>loadParts(failed);
 }
 refresh();
}

function render(){
 const rows=selectedPapers();
 renderTrends();
 $('trend-selection').hidden=!state.trend;
 if(state.trend)$('reset-trend').textContent=state.trend.label+' · '+trendWindow.days+' 天 · '+state.trend.ids.length+' 篇  ×';
 $('papers').innerHTML=rows.length?rows.slice(0,state.limit).map(renderCard).join(''):`<div class="empty"><strong>${complete()?'这里暂时没有匹配的内容。':'已载入的记录中暂无匹配，完整数据尚未载入。'}</strong><p>${state.view==='strict'?'尚未满足正式发表、研究论文和官方代码核验三个条件；不会用未核验记录填充。':'尝试扩大时间范围，或清除主题与来源筛选。'}</p><button class="button" id="clear-filters">清除筛选</button></div>`;
 $('result-count').textContent=`${rows.length} 篇匹配 · 显示 ${Math.min(rows.length,state.limit)} 篇`;
 $('hero-title').textContent=views[state.view][2]||'把新论文，放在一起。';
 $('view-title').textContent=research.heading()||views[state.view][0];
 $('view-help').textContent=research.help()||views[state.view][1];
 $('breadcrumb-view').textContent=state.view==='all'?'全部论文':views[state.view][0];
 if(!tools.includes(state.view))renderStats();
 $('nav-saved').textContent=D.papers.filter(p=>saved.has(p.id)).length;
 $('load-more').style.display=rows.length>state.limit?'inline-block':'none';
 document.querySelectorAll('[data-view]').forEach(b=>{
  const active=b.dataset.view===state.view;
  b.classList.toggle('active',active);
  b.setAttribute('aria-pressed',String(active));
 });
 document.querySelectorAll('[data-topic]').forEach(b=>b.classList.toggle('active',b.dataset.topic===state.topic));
 const clear=$('clear-filters');if(clear)clear.onclick=research.clearResults;
}
function showHealth(){
 const labels={ok:'本次完成',error:'抓取失败',partial:'部分完成',unavailable:'待公开 / 待核对',untested:'尚未在线实测'};
 $('health-list').innerHTML=Object.entries(D.meta.sources).map(([name,s])=>`<div class="health-row"><strong>${esc(name)}</strong><span class="health-status ${esc(s.status)}">${esc(labels[s.status]||s.status)}</span><small>最近完整成功：${esc(timeLabel(s.last_success_at))} · 本次读取 ${Number(s.fetched)||0} 条元数据 · 本次新增 ${Number(s.added)||0} 条相关记录<br>${esc(s.note||'无额外说明')}</small></div>`).join('')||'<p>尚未运行采集程序。</p>';
 $('health-dialog').showModal();
}
$('health-button').onclick=showHealth;$('mode-badge').onclick=showHealth;$('close-health').onclick=()=>$('health-dialog').close();
$('health-dialog').addEventListener('click',event=>{if(event.target===$('health-dialog')){let r=$('health-dialog').getBoundingClientRect();if(event.clientX<r.left||event.clientX>r.right||event.clientY<r.top||event.clientY>r.bottom)$('health-dialog').close()}});
document.addEventListener('click',event=>{
 const save=event.target.closest('[data-save]');if(save){let id=save.dataset.save;saved.has(id)?saved.delete(id):saved.add(id);storeSaved();render();return}
 const view=event.target.closest('[data-view]');if(view){
  if(state.trend&&view.dataset.view==='all'){resetFilters();render()}
  location.hash=view.dataset.view;activateView();window.scrollTo(0,0);return
 }
 const topic=event.target.closest('[data-topic]');if(topic){state.trend=null;state.topic=topic.dataset.topic;state.limit=25;render()}
});
for(const id of ['source','period','sort','date-field','focus','also-topic','scope'])$(id).onchange=()=>{state.limit=25;render()};
for(const id of ['search','include','exclude'])$(id).oninput=()=>{state.limit=25;render()};
$('precision').hidden=false;
$('reset-precision').onclick=()=>{research.resetPrecision();state.limit=25;render()};
$('load-more').onclick=()=>{state.limit+=25;render()};
$('export').onclick=()=>{
 const rows=selectedPapers();const payload={exported_at:new Date().toISOString(),mode:D.meta.mode,papers:rows,bookmarked_ids:[...saved]};
 const blob=new Blob([JSON.stringify(payload,null,2)],{type:'application/json;charset=utf-8'});const href=URL.createObjectURL(blob),a=document.createElement('a');a.href=href;a.download=`paper-radar-${new Date().toISOString().slice(0,10)}.json`;a.click();setTimeout(()=>URL.revokeObjectURL(href),1000);notify(`已导出 ${rows.length} 条记录`);
};
$('side-topics').innerHTML=D.topics.map(t=>`<button class="side-topic" data-topic="${esc(t.id)}">${esc(t.label)}</button>`).join('');
$('topic-chips').innerHTML=`<button class="chip active" data-topic="">全部主题</button>`+D.topics.map(t=>`<button class="chip" data-topic="${esc(t.id)}">${esc(t.label)}</button>`).join('');
for(const section of ['all','reports','blogs'])$('nav-'+section).textContent=D.counts[section];
$('subtitle').textContent=D.meta.subtitle;$('timezone').textContent=D.meta.timezone;
$('updated').textContent=timeLabel(preview?D.meta.last_run.checked_at:D.meta.last_run.finished_at);$('update-label').textContent=preview?'人工样例核对日期':'最近采集运行结束';
const health=Object.values(D.meta.sources),bad=health.filter(s=>s.status==='error').length,partial=health.filter(s=>s.status==='partial').length;
$('mode-badge').textContent=preview?'离线样例 · 来源状态 ↗':`来源状态 ${bad?'⚠':'↗'}`;
if(preview){$('notice').textContent='当前为离线预览，展示少量论文、研究报告和博客样例。生产页面按来源提供的标题、简介与日期更新。'}
else if(!D.meta.last_run.finished_at){$('notice').textContent='尚未采集数据。请运行 python run.py 或启用 GitHub Actions；重新打开网页不会触发抓取。'}
else if(Date.now()-timestamp(D.meta.last_run.finished_at)>36*3600000){$('notice').classList.add('error');$('notice').textContent='超过 36 小时没有新的采集运行记录。页面仍显示上次数据，请检查定时任务。'}
else if(bad||partial){$('notice').classList.add('error');$('notice').textContent=`全站最近一次采集有 ${[bad&&bad+' 个来源失败',partial&&partial+' 个来源部分完成'].filter(Boolean).join('、')}。历史记录已保留，详情见来源状态。`}
else{$('notice').classList.add('live');$('notice').textContent='已完成最近一次采集。公开会集尚未发布的来源会单独标注；每日检查不代表每日都有新内容。'}
$('footer-meta').textContent=`页面构建 ${timeLabel(D.meta.generated_at)} · ${D.meta.display_truncated?'当前网页已截断，更多历史记录在数据文件中':'所有摘要和状态均附来源链接'} · 不自动下载付费全文`;
function navigate(){
 const previous=state.view;
 activateView();
 if(location.hash==='#trends')$('trends').scrollIntoView();
 else if(tools.includes(state.view)){
  if(previous===state.view&&state.detail)$('research-panel').scrollIntoView();
  else window.scrollTo(0,0);
 }
}
window.addEventListener('hashchange',navigate);
$('startup').hidden=true;
document.body.classList.add('ready');
navigate();
loadParts(D.parts);
})();
