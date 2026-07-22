const state={topics:[]};
const $=s=>document.querySelector(s);
const esc=s=>String(s??'').replace(/[&<>'"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;',"'":'&#39;','"':'&quot;'}[c]));
const riskLabel={low:'低风险',medium:'中风险',high:'高风险'};
async function load(){
  try{
    const data=await fetch('output_202511/topics_interaction_v2.json').then(r=>{if(!r.ok)throw Error(r.status);return r.json()});
    state.topics=data.topics||[];
    $('#candidateCount').textContent=data.session_candidate_count??data.candidate_count??'—';
    $('#topicCount').textContent=data.topic_count??state.topics.length;
    $('#categoryCount').textContent=data.categories?.length||8;
    const cats=[...new Set(state.topics.map(x=>x.category))];
    $('#categoryFilter').innerHTML='<option value="">全部分类</option>'+cats.map(v=>`<option>${esc(v)}</option>`).join('');
    render();
  }catch(e){
    $('#cards').innerHTML='<div class="loading">新版聊点尚未生成或部署，请先运行 DeepSeek 提炼脚本。</div>';
    $('#resultCount').textContent='结果尚未生成';
  }
}
function render(){
  const q=$('#searchInput').value.trim().toLowerCase(),cat=$('#categoryFilter').value,risk=$('#riskFilter').value;
  const list=state.topics.filter(x=>(!cat||x.category===cat)&&(!risk||x.risk===risk)&&(!q||`${x.topic} ${x.opening} ${x.follow_up} ${x.evidence?.customer_reply}`.toLowerCase().includes(q))).sort((a,b)=>(b.evidence?.interaction_score||0)-(a.evidence?.interaction_score||0));
  $('#resultCount').textContent=`找到 ${list.length} 条聊点`;
  $('#cards').innerHTML=list.map((x,i)=>`<article class="script-card topic-card"><div class="card-top"><span class="tag">${esc(x.category)}</span><span class="rank">#${i+1}</span></div><p class="topic-key">${esc(x.topic_key)}</p><h3>${esc(x.topic)}</h3><blockquote>${esc(x.opening)}</blockquote><dl><dt>后续追问</dt><dd>${esc(x.follow_up)}</dd><dt>适用客户</dt><dd>${esc(x.applicable_customer)}</dd></dl><div class="evidence"><span>互动分 <b>${esc(x.evidence?.interaction_score)}</b></span><span>${esc(x.evidence?.round_count)} 轮 · ${esc(x.evidence?.reply_minutes)} 分钟回复</span><span class="risk ${esc(x.risk)}">${riskLabel[x.risk]||esc(x.risk)}</span></div><details><summary>查看真实回复与原始片段</summary><p class="real-reply"><b>客户首次有效回复：</b>${esc(x.evidence?.customer_reply)}</p><pre>${esc(x.evidence?.conversation_excerpt)}</pre></details></article>`).join('')||'<div class="loading">没有匹配结果</div>';
}
['categoryFilter','riskFilter'].forEach(id=>$(`#${id}`).addEventListener('change',render));
$('#searchInput').addEventListener('input',render);
load();
