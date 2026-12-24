// Each slider changes a single quantity in the worked example, never a paper's data.
function mathematicsLabs(){
 const pct=x=>(100*x).toFixed(1)+'%';
 return {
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
  const button=id=>`<button data-rd-math="${id}">${esc(byId.get(id).name)} ↗</button>`;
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
     <select id="math-path">${tracks.map((t,i)=>`<option value="${i}" ${track===t?'selected':''}>${esc(t[0])}</option>`).join('')}</select>
     <a href="#results" data-results>查看论文 · 本节命中 ${current.direct} 篇 ↓</a>
    </div>
    <div class="math-steps">${track[1].map((k,i)=>`<a href="#math/${k}" ${k===current.id?'aria-current="step"':''}>${i+1}　${esc(byId.get(k).name)}</a>`).join('<span>→</span>')}
     <span>→</span>${termLink(track[2])}</div>
   </div>`;
 }
 function menu(){
  const groups=[...new Set(units.map(u=>u.group))];
  const picker=`<div class="rs-top math-picker"><label for="math-unit">数学目录</label>
   <select id="math-unit">${groups.map(group=>`<optgroup label="${esc(group)}">${units.filter(u=>u.group===group).map(u=>
    `<option value="${u.id}" ${u===current?'selected':''}>${esc(u.name)} · ${u.direct} 篇</option>`).join('')}</optgroup>`).join('')}</select>
   </div>`;
  return `${picker}<nav aria-label="数学学习目录">${groups.map(group=>
   `<div><strong>${esc(group)}</strong>${units.filter(u=>u.group===group).map(u=>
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
 function view(){
  const u=current, example=u.example_id&&paper(u.example_id), hit=example?.math_hits?.find(h=>h.id===u.id);
  const fresh=units.filter(v=>v.added).sort((a,b)=>b.added-a.added);
  return `${path()}<div class="rs-theory math-page">
   ${menu()}
   <section class="rs-box">
    <div class="rs-top"><h2>${esc(u.name)}</h2><span>${esc(u.english)}</span></div>
    <p class="rs-intro">${esc(u.intuition)}</p>
    ${u.requires.length?`<div class="math-prior">建议先读　${u.requires.map(link).join(' · ')}</div>`:''}
    <div class="rs-formula"><b>${esc(u.formula)}</b><p>${esc(u.definition)}</p></div>
    <h3>成立条件与结论</h3><p>${esc(u.theorem)}</p>
    <details class="math-proof"><summary>逐步推导 · ${u.steps.length} 步</summary>
     <ol>${u.steps.map(s=>`<li>${esc(s)}</li>`).join('')}</ol>
    </details>
    <a class="rs-source" href="${esc(url(u.source.url))}" target="_blank" rel="noopener noreferrer">教材与讲义 · ${esc(u.source.title)} ↗</a>
    <h3>智能体算例</h3><p>${esc(u.example)}</p>${lab(u)}
    <h3>读论文时核对</h3><p>${esc(u.check)}</p>
    ${hit?`<div class="math-sample"><button data-open="${esc(example.id)}">${esc(example.title)} ↗</button>${excerpt(example,hit)}</div>`:''}
    <div class="rs-related math-links"><b>关联理论</b>${u.links.map(termLink).join('')}</div>
    <details class="math-terms"><summary>本节匹配的英文术语</summary>${esc(u.terms.join(' · '))}</details>
   </section>
  </div>
  <section class="math-feed">
   <div>全站共 ${direct} 篇论文提及数学术语${latest?'，其中 '+esc(latest)+' 首次收录 '+added+' 篇':''}。每篇只计一次。</div>
   ${fresh.length?`<div class="math-fresh">当日涉及${fresh.map(v=>`<a href="#math/${v.id}">${esc(v.name)} +${v.added}</a>`).join('')}</div>`:''}
   <div class="rs-top"><strong>${esc(u.name)}</strong><div class="rs-switch" role="group" aria-label="数学论文筛选">
    ${Object.entries(labels).map(([key,label])=>`<button data-math-filter="${key}" aria-pressed="${key===mode}" ${u[key]?'':'disabled'}>${label} ${u[key]}</button>`).join('')}
   </div></div>
   <small>当日按首次收录日统计。建议补读仅包含未命中本节术语、但涉及关联理论的论文。计数覆盖全库，列表可继续筛选。</small>
  </section>`;
 }
 panel.addEventListener('change',e=>{
  if(e.target.id==='math-unit')location.hash='math/'+e.target.value;
  if(e.target.id!=='math-path')return;
  track=tracks[+e.target.value];
  const id=track[1][0];
  if(id===current.id)panel.innerHTML=view();
  else location.hash='math/'+id;
 });
 panel.addEventListener('input',e=>{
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
 return {route,accepts,heading,help,card,reading,theoryLinks,view,fromReader,leave:()=>{origin=null}};
}
