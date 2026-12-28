// Each slider changes a single quantity in the worked example, never a paper's data.
function mathematicsLabs(){
 const pct=x=>(100*x).toFixed(1)+'%';
 const entropy=x=>x===0||x===1?0:-x*Math.log2(x)-(1-x)*Math.log2(1-x);
 return {
  'markov-inequality':['工具调用次数阈值',1,60,1,15,' 次',x=>
   '平均调用 3 次时，达到该阈值的概率上界为 min(1, 3/'+x+')，约 '+pct(Math.min(1,3/x))+'。'],
  'chebyshev-inequality':['偏离均值的幅度',5,40,1,15,' 分',x=>
   '标准差为 5 分时，偏差达到该幅度的概率上界为 25/'+(x*x)+'，约 '+pct(25/(x*x))+'。'],
  'confidence-interval':['样本均值之差',-5,8,.5,3,' 分',x=>
   '保持 25 个独立的配对差值和样本标准差 5，95% 区间约为 ['+(x-2.064).toFixed(2)+', '+(x+2.064).toFixed(2)+'] 分。'],
  'importance-sampling':['目标分布中简单任务占比',0,100,5,80,'%',x=>
   '两类权重分别为 '+(x/50).toFixed(2)+'、'+(2-x/50).toFixed(2)+'，目标均值为 '+(.5+x/200).toFixed(3)+'。'],
  'thompson-sampling':['工具 A 连续成功次数',0,20,1,1,' 次',x=>
   '工具 B 还没有反馈。下次抽样时 A 胜出的概率为 '+(x+1)+'/'+(x+2)+'，约 '+pct((x+1)/(x+2))+'。'],
  'jensen-shannon':['B 选择检索的概率',0,100,5,50,'%',x=>
   'A 始终检索。等权 JS 散度约为 '+(entropy(.5+x/200)-entropy(x/100)/2).toFixed(3)+' 比特。'],
  'total-variation':['从检索转给其他动作的概率',0,50,5,30,'%',x=>
   '按 1∶2 分给计算和提交，检索概率变为 '+(50-x)+'%。全变差距离为 '+(x/100).toFixed(2)+'。'],
  'cross-entropy':['计算器的预测概率',1,100,1,80,'%',x=>
   '目标总是计算器，交叉熵为 −ln('+(x/100).toFixed(2)+')，约 '+(-Math.log(x/100)).toFixed(3)+' 纳特。'],
  'stochastic-gradient-descent':['第一条轨迹的抽样概率',0,100,5,50,'%',x=>
   '不加权时，抽样梯度的期望为 '+(4-.06*x).toFixed(2)+'，均匀抽样时为 1。'],
  'principal-component-analysis':['第一项特征方差',0,10,.5,4,'',x=>
   '协方差仍为 0，第二项方差为 1。第一主成分保留 '+pct(Math.max(x,1)/(1+x))+' 的总方差。'],
  'conditional-probability':['报警前的答错率',1,99,1,10,'%',x=>
   '报警后的答错率约为 '+pct(.8*x/(.8*x+.2*(100-x)))+'，保持检出率 80%、误报率 20% 不变。'],
  expectation:['困难任务占比',0,100,5,30,'%',x=>
   '总体成功率为 '+pct(.9*(1-x/100)+.4*x/100)+'，两类任务各自的成功率保持不变。'],
  variance:['两个智能体的相关系数',0,1,.05,.5,'',r=>
   '平均分方差为 '+(.08*(1+r)).toFixed(3)+'。两个智能体各自的方差均为 0.16。'],
  'union-bound':['工具调用次数上限',1,100,1,5,' 次',n=>
   '每个位置出错概率至多为 1% 时，至少出错一次的概率上界为 '+n+'%。'],
  hoeffding:['预先固定的独立测试题数',20,600,10,200,' 道',n=>
   '成功率偏差达到 10 个百分点的概率上界为 '+(Math.ceil(10000*Math.min(1,2*Math.exp(-.02*n)))/100).toFixed(2)+'%（向上取整至小数点后两位）。'],
  martingale:['最迟停止轮次',1,2,1,2,' 轮',n=>n===1?
   '第 1 轮结束，得 +1 和 −1 的概率各为 1/2，期望为 0。':
   '最多 2 轮，首轮为正就停。最终亏分的概率降至 1/4，但亏一次要扣 2 分，期望仍为 0。'],
  'inner-product':['第一段记忆向量的横坐标',1,6,1,2,'',x=>
   '第一段的点积为 '+(3*x)+'，余弦仍为 0.6。第二段的点积为 4，余弦为 0.8。'],
  svd:['保留的秩',0,2,1,1,'',k=>
   '保留最大的 '+k+' 个奇异值，最小平方误差为 '+[25,9,0][k]+'。'],
  gradient:['概率增量 h',-.4,.4,.05,.1,'',h=>
   '一阶估计损失为 '+(.16-.8*h).toFixed(4)+'，实际损失为 '+((.4-h)**2).toFixed(4)+'，差值为 '+(h*h).toFixed(4)+'。'],
  convexity:['第一名智能体的权重',0,100,5,50,'%',x=>
   '加权预测的损失为 '+((.2+.002*x)**2).toFixed(4)+'，各自损失的加权平均为 '+(.04+.0012*x).toFixed(4)+'。'],
  'gradient-descent':['学习率 η',.05,1.2,.05,.25,'',a=>
   '一步后 x = '+(1+4*a).toFixed(2)+'，损失从 4 变为 '+((4*a-2)**2).toFixed(2)+'。'+(a>.5?'已超出这里 η ≤ 1/L 的保证范围。':'满足 η ≤ 1/L。')],
  duality:['乘子 λ',0,2,.1,1,'',a=>
   '对偶下界为 '+(Math.min(1,a)-.4*a).toFixed(2)+'，与可行最优值 0.60 相差 '+Math.abs(.6-Math.min(1,a)+.4*a).toFixed(2)+'。'],
  gibbs:['参考策略选择工具一的概率',1,99,1,80,'%',x=>
   '保持真实策略等概率，平均额外对数损失为 '+Math.abs(.5*Math.log(2500/(x*(100-x)))).toFixed(3)+' 纳特。'],
  'chain-rule':['第二次查询的位次',1,2,1,2,'',i=>
   '首次已知第一位，再查第 '+i+' 位会增加 '+(i-1)+' 比特信息，两次合计 '+i+' 比特。'],
  markov:['最多尝试次数',1,6,1,2,' 次',n=>
   '保持每次未完成时成功率为 60%，截至第 '+n+' 次的完成概率约为 '+pct(1-.4**n)+'。'],
  contraction:['从零开始更新的轮次',0,10,1,3,' 轮',n=>
   '价值估计为 '+(4-4*.5**n).toFixed(4)+'，与不动点 4 相差 '+(4*.5**n).toFixed(4)+'。'],
  bellman:['工具调用成本',0,.4,.01,.1,' 分',c=>
   '调用价值为 '+(.72-c).toFixed(2)+'，直接提交为 0.60。'+(c===.12?'两种选择等价。':c<.12?'调用工具更优。':'直接提交更优。')],
  minimax:['巡检第一条路线的概率',0,100,5,50,'%',x=>
   '若对手选择对你最不利的路线，你的期望得分为 '+(-Math.abs(x/50-1)).toFixed(2)+'。']
 };
}

function createMathematics({D,$,esc,url,terms,termLink,paper,resetFilters,render}){
 const {units,direct,added}=D.mathematics, latest=D.learning.latest;
 const byId=new Map(units.map(u=>[u.id,u]));
 const panel=$('research-panel'), labs=mathematicsLabs();
 const calendar=D.mathematics.calendar;
 const basics=units.filter(u=>!u.kind);
 const dynamic=units.filter(u=>u.kind).sort((a,b)=>b.added-a.added||
  b.activated.localeCompare(a.activated)||b.direct-a.direct||a.id.localeCompare(b.id));
 let historyDay=latest||calendar[0]?.day;
 const tracks=[
  ['报警后，答错的概率有多大？',['conditional-probability','expectation','variance'],'calibration'],
  ['何时可以停止采样？',['expectation','union-bound','hoeffding','martingale'],'optimal-stopping'],
  ['怎样检索和压缩智能体记忆？',['inner-product','svd'],'rate-distortion'],
  ['怎样控制策略更新的步长？',['inner-product','gradient','gradient-descent'],'policy-improvement'],
  ['新观测能减少多少不确定性？',['convexity','gibbs','chain-rule'],'conditional-mi'],
  ['值得再调用一次工具吗？',['expectation','markov','contraction','bellman'],'value-of-information'],
  ['对手会应对时，怎样保证收益？',['convexity','duality','minimax'],'nash']
 ];
 const labels={direct:'原文提及',added:'当日提及',related:'建议补读'};
 let current,mode,track,origin;
 function fromReader(id,key){
  origin=paper(id);
  const dest='#math/'+key;
  if(location.hash===dest)panel.innerHTML=view();
  else location.hash=dest;
  window.scrollTo(0,0);
 }
 function route(key){
  current=byId.get(key)||units[0];
  if(!track?.[1].includes(current.id))track=tracks.find(t=>t[1].includes(current.id))||tracks[0];
  mode=current.direct||!current.related?'direct':'related';
 }
 function accepts(p){
  if(mode==='related')return p.math_related?.includes(current.id);
  return (mode!=='added'||p.seen_day===latest)&&p.math_hits?.some(h=>h.id===current.id);
 }
 function heading(){
  return current.name+' · '+(mode==='added'?latest+' 首次收录':labels[mode]);
 }
 function help(){
  return mode==='related'?'这些论文涉及相关理论，标题和摘要未命中本节术语。可结合下方提示补读。':
   '高亮部分来自标题或摘要。提到相关术语并不意味着作者采用或证明了本节定理。';
 }
 function link(id){
  return `<a href="#math/${id}">${esc(byId.get(id).name)}</a>`;
 }
 function theoryLinks(t){
  const related=units.filter(u=>u.links.includes(t.id));
  return related.length?`<div class="rs-related math-links"><b>数学基础</b>${related.map(u=>link(u.id)).join('')}</div>`:'';
 }
 function reasons(p,u){
  return [...(p.concepts||[]),...(p.emerging||[])].filter(k=>u.links.includes(k));
 }
 function excerpt(p,h){
  const s=p[h.field], left=s.slice(0,h.start), right=s.slice(h.end);
  const before=Array.from(left).slice(-56).join(''), after=Array.from(right).slice(0,76).join('');
  return `<div class="math-quote"><b>${h.field==='title'?'标题':'摘要'}</b> ${before.length<left.length?'…':''}${esc(before)}<mark>${esc(s.slice(h.start,h.end))}</mark>${esc(after)}${after.length<right.length?'…':''}</div>`;
 }
 function card(p){
  const hit=p.math_hits?.find(h=>h.id===current.id);
  if(hit)return excerpt(p,hit);
  return `<div class="learn-card">补读依据 · ${reasons(p,current).map(termLink).join('')}</div>`;
 }
 function reading(p){
  const hits=p.math_hits||[], related=p.math_related||[];
  if(!hits.length&&!related.length)return '';
  const button=id=>`<button data-rd-math="${id}">${byId.get(id).kind==='candidate'?'候选 · ':''}${esc(byId.get(id).name)} ↗</button>`;
  const suggestions=related.map(id=>byId.get(id)).map(u=>({u,via:reasons(p,u)}))
   .sort((a,b)=>b.via.length-a.via.length).slice(0,3);
  return `<section class="math-reader"><h3>数学基础与推导</h3>
   ${hits.length?'<p>原文提到了以下术语，定理是否适用还需核对正文。</p>':''}
   ${hits.map(h=>`<div>${button(h.id)}${excerpt(p,h)}<p>${esc(byId.get(h.id).check)}</p></div>`).join('')}
   ${suggestions.length?`<p>建议补读 · 根据相关概念推荐</p>${suggestions.map(({u,via})=>
    `<div class="rd-actions">${button(u.id)}<span>关联概念 · ${esc(terms.get(via[0]).name)}</span></div>`).join('')}`:''}
  </section>`;
 }
 function path(){
  return `<div class="math-path">
    ${origin?`<button class="math-back" data-open="${esc(origin.id)}">← 继续读这篇论文　${esc(origin.title)}</button>`:''}
    <div class="rs-top"><label for="math-path">按研究问题学习</label>
     <select id="math-path">${current.kind?'<option selected value="">选择学习路径</option>':''}${tracks.map((t,i)=>`<option value="${i}" ${!current.kind&&track===t?'selected':''}>${esc(t[0])}</option>`).join('')}</select>
     <a href="#results" data-results>查看论文 · 本节命中 ${current.direct} 篇 ↓</a>
    </div>
    <div class="math-steps" ${current.kind?'hidden':''}>${track[1].map((k,i)=>`<a href="#math/${k}" ${k===current.id?'aria-current="step"':''}>${i+1}　${esc(byId.get(k).name)}</a>`).join('<span>→</span>')}
     <span>→</span>${termLink(track[2])}</div>
   </div>`;
 }
 function menu(){
  const groups=[...new Set(basics.map(u=>u.group))];
  const picker=`<div class="rs-top math-picker"><label for="math-unit">数学目录</label>
   <select id="math-unit">${current.kind?`<option selected value="${current.id}">${esc(current.name)}</option>`:''}${groups.map(group=>`<optgroup label="${esc(group)}">${basics.filter(u=>u.group===group).map(u=>
    `<option value="${u.id}" ${u===current?'selected':''}>${esc(u.name)} · ${u.direct} 篇</option>`).join('')}</optgroup>`).join('')}</select>
   </div>`;
  return `${picker}<nav aria-label="数学学习目录">${current.kind?`<div><strong>正在阅读 · ${current.kind==='extension'?'扩展课':'候选术语'}</strong><a aria-current="page" href="#math/${current.id}">${esc(current.name)}</a></div>`:''}${groups.map(group=>
   `<div><strong>${esc(group)}</strong>${basics.filter(u=>u.group===group).map(u=>
    `<a href="#math/${u.id}" ${u===current?'aria-current="page"':''}>${esc(u.name)} <small title="命中术语的论文数">${u.direct}</small></a>`).join('')}</div>`).join('')}
   <small>数字为提及相关术语的论文数。</small></nav>`;
 }
 function lab(u){
  const settings=labs[u.id];
  if(!settings)return '';
  const [label,min,max,step,value,suffix,answer]=settings;
  return `<div class="math-lab"><label for="math-range">${label} <strong id="math-value">${value}${suffix}</strong></label>
   <input type="range" min="${min}" max="${max}" step="${step}" value="${value}" id="math-range">
   <output for="math-range" id="math-answer">${esc(answer(value))}</output></div>`;
 }
 function searchCatalog(query){
  const q=query.trim().toLowerCase();
  return dynamic.filter(u=>[u.name,u.english,...u.terms].some(t=>t.toLowerCase().includes(q)));
 }
 function catalogOptions(entries=dynamic){
  const options=[['extension','扩展课程'],['candidate','论文候选术语']].map(([kind,label])=>{
   const matches=entries.filter(u=>u.kind===kind);
   return matches.length?`<optgroup label="${label}">${matches.map(u=>
    `<option value="${u.id}" ${current===u?'selected':''}>${esc(u.name)} · ${u.direct} 篇${u.added?' · 当日 +'+u.added:''}</option>`).join('')}</optgroup>`:'';
  }).join('');
  return `<option value="">${options?'选择知识点查看依据':'没有匹配的扩展知识点'}</option>${options}`;
 }
 function additions(day){
  const row=calendar.find(r=>r.day===day);
  if(!row)return '';
  const names=row.ids.map(link).join('');
  const recent=calendar.find(r=>r.ids.length);
  if(!names&&recent)return `<div class="math-fresh">当日无新增，最近新增于 ${recent.day} ${recent.ids.slice(0,4).map(link).join('')}</div>`;
  return `<div class="math-fresh">${row.ids.length?'新增 '+row.ids.length+' 项':'当日没有新知识点达到收录条件。'}${names}</div>`;
 }
 function catalog(){
  if(!dynamic.length)return '';
  const expanded=dynamic.filter(u=>u.kind==='extension').length;
  const today=calendar.find(row=>row.day===latest);
  const groups=[...new Set(dynamic.map(v=>v.group))];
  const dates=calendar.filter(r=>r.ids.length||r.day===latest);
  return `<section class="math-catalog" aria-label="每日数学知识点">
    <div class="rs-top"><strong>从论文发现</strong>
     <span>${basics.length} 节基础课 · ${expanded} 节扩展课 · ${dynamic.length-expanded} 个候选术语</span>
     ${today?`<span>${esc(latest)} 收录 ${added} 篇相关论文，新增 ${today.ids.length} 项知识点</span>`:''}
    </div>
    <div class="rs-top math-search">
     <input id="math-find" type="search" placeholder="搜索中英文扩展知识点" aria-label="搜索中英文扩展知识点">
     <select id="math-discovered" aria-label="选择扩展课或论文候选术语">${catalogOptions()}</select>
     <label for="math-history">回看新增</label>
     <select id="math-history" aria-label="回看知识点新增日期">${dates.map(r=>
      `<option value="${r.day}" ${r.day===historyDay?'selected':''}>${r.day} · ${r.ids.length} 项</option>`).join('')}</select>
    </div>
    <div id="math-new">${additions(historyDay)}</div>
    <div id="math-found" aria-live="polite"></div>
    <details class="math-terms math-browse"><summary>按方向浏览全部扩展内容 · ${dynamic.length} 项</summary>
     ${groups.map(group=>`<h3>${esc(group)}</h3><div class="math-fresh">${dynamic.filter(v=>v.group===group).map(v=>
      `<a href="#math/${v.id}">${v.kind==='extension'?'课程 · ':''}${esc(v.name)} · ${v.direct}</a>`).join('')}</div>`).join('')}
    </details>
    <details class="math-terms"><summary>怎样收录新知识点</summary>
     基础课始终保留。扩展课在论文中匹配到专门术语后开放。候选术语由词形规则发现，至少要有两篇不同题名的论文支持，可能存在同名或歧义。
     新增日期按当前归档中支持论文的首次收录日推算，摘要修订可能改变日期。当天新收录的论文也可能只涉及已有知识点。
     目录中的篇数只计算当前检索范围，早期论文在条目中保留原文片段。</details>
  </section>`;
 }
 function sources(u){
  if(!u.evidence?.length)return '';
  return `<div class="math-sources"><h3>原文依据</h3>${u.evidence.map(v=>{
   const label=esc(v.title)+' ↗';
   const open=v.public&&paper(v.id);
   const target=open?`<button data-open="${esc(v.id)}">${label}</button>`:
    url(v.url)?`<a href="${esc(url(v.url))}" target="_blank" rel="noopener noreferrer">${label}</a>`:esc(v.title);
   return `<div class="math-sample"><small>${esc(v.day||'日期未知')} · ${v.public?'首次收录':'历史归档'}</small>
    ${target}<div class="math-quote"><b>${v.field==='title'?'标题':'摘要'}</b>
     ${esc(v.before)}<mark>${esc(v.quote)}</mark>${esc(v.after)}</div></div>`;
  }).join('')}</div>`;
 }
 function details(u){
  if(u.kind==='candidate')return `<div class="rs-formula"><strong>候选术语 · 待核对</strong>
   <p>请对照下面的原文，核对不同论文对该术语的定义和假设是否一致。仅凭标题或摘要无法确认定理内容。</p></div>`;
  return `<div class="rs-formula"><b>${esc(u.formula)}</b><p>${esc(u.definition)}</p></div>
    <h3>成立条件与结论</h3><p>${esc(u.theorem)}</p>
    <details class="math-proof"><summary>逐步推导 · ${u.steps.length} 步</summary>
     <ol>${u.steps.map(s=>`<li>${esc(s)}</li>`).join('')}</ol>
    </details>
    <a class="rs-source" href="${esc(url(u.source.url))}" target="_blank" rel="noopener noreferrer">教材与讲义 · ${esc(u.source.title)} ↗</a>
    <h3>智能体算例</h3><p>${esc(u.example)}</p>${lab(u)}`;
 }
 function refresh(){
  const box=panel.querySelector('.math-sources');
  if(box&&current?.kind)box.outerHTML=sources(current);
 }
 function view(){
  const u=current, example=u.example_id&&paper(u.example_id), hit=example?.math_hits?.find(h=>h.id===u.id);
  const fresh=units.filter(v=>v.added).sort((a,b)=>b.added-a.added);
  return `${catalog()}${path()}<div class="rs-theory math-page">
   ${menu()}
   <section class="rs-box">
    <div class="rs-top"><h2>${esc(u.name)}</h2><span>${esc(u.english)}</span></div>
    ${u.kind?`<p class="math-meta">${u.kind==='extension'?'扩展课程':'论文候选术语'} · ${esc(u.group)} · 归档中有 ${u.support} 篇不同题名的论文支持
     ${u.first&&u.first!==u.activated?' · 首次出现 '+esc(u.first):''}${u.activated?' · 达到收录条件 '+esc(u.activated):''}</p>`:''}
    <p class="rs-intro">${esc(u.intuition)}</p>
    ${u.requires.length?`<div class="math-prior">建议先读　${u.requires.map(link).join(' · ')}</div>`:''}
    ${details(u)}
    <h3>读论文时核对</h3><p>${esc(u.check)}</p>
    ${u.kind?sources(u):hit?`<div class="math-sample"><button data-open="${esc(example.id)}">${esc(example.title)} ↗</button>${excerpt(example,hit)}</div>`:''}
    ${u.links.length?`<div class="rs-related math-links"><b>关联理论</b>${u.links.map(termLink).join('')}</div>`:''}
    ${u.neighbors.length?`<div class="rs-related math-links"><b>同篇提及</b>${u.neighbors.map(n=>`<span>${link(n.id)} · ${n.count} 篇</span>`).join('')}</div>`:''}
    <details class="math-terms"><summary>本节匹配的英文术语</summary>${esc(u.terms.join(' · '))}</details>
   </section>
  </div>
  <section class="math-feed">
   <div>检索范围内共 ${direct} 篇论文提及数学术语${latest?'，其中 '+esc(latest)+' 首次收录 '+added+' 篇':''}。每篇只计一次。</div>
   ${fresh.length?`<div class="math-fresh">当日涉及${fresh.map(v=>`<a href="#math/${v.id}">${esc(v.name)} +${v.added}</a>`).join('')}</div>`:''}
   <div class="rs-top"><strong>${esc(u.name)}</strong><div class="rs-switch" role="group" aria-label="数学论文筛选">
    ${Object.entries(labels).map(([key,label])=>`<button data-math-filter="${key}" aria-pressed="${key===mode}" ${u[key]?'':'disabled'}>${label} ${u[key]}</button>`).join('')}
   </div></div>
   <small>当日按首次收录日统计。建议补读仅包含未命中本节术语、但涉及关联理论的论文。计数覆盖可检索论文，列表可继续筛选。</small>
  </section>`;
 }
 panel.addEventListener('change',e=>{
  if(e.target.id==='math-unit')location.hash='math/'+e.target.value;
  if(e.target.id==='math-discovered'&&e.target.value)location.hash='math/'+e.target.value;
  if(e.target.id==='math-history'){
   historyDay=e.target.value;
   $('math-new').innerHTML=additions(historyDay);
  }
  if(e.target.id!=='math-path'||e.target.value==='')return;
  track=tracks[+e.target.value];
  const id=track[1][0];
  if(id===current.id)panel.innerHTML=view();
  else location.hash='math/'+id;
 });
 panel.addEventListener('input',e=>{
  if(e.target.id==='math-find'){
   const entries=searchCatalog(e.target.value);
   $('math-discovered').innerHTML=catalogOptions(entries);
   $('math-found').innerHTML=e.target.value.trim()?`<div class="math-fresh">匹配 ${entries.length} 项 ${entries.slice(0,8).map(u=>link(u.id)).join('')}</div>`:'';
  }
  if(e.target.id!=='math-range')return;
  const x=+e.target.value, settings=labs[current.id];
  $('math-value').textContent=x+settings[5];
  $('math-answer').textContent=settings[6](x);
 });
 panel.addEventListener('click',e=>{
  const b=e.target.closest('[data-math-filter]');
  if(!b)return;
  mode=b.dataset.mathFilter;
  for(const btn of panel.querySelectorAll('[data-math-filter]'))btn.setAttribute('aria-pressed',String(btn===b));
  resetFilters();render();$('results').scrollIntoView();
 });
 return {route,accepts,heading,help,card,reading,theoryLinks,view,refresh,fromReader,leave:()=>{origin=null}};
}
