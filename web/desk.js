"use strict";
// The browser keeps only the current working set. No storage APIs or remote assets.
const $=id=>document.getElementById(id)
const esc=s=>String(s??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;")
const copy=value=>JSON.parse(JSON.stringify(value))
const paths={
 plus:"M12 5v14M5 12h14",close:"m6 6 12 12M18 6 6 18",back:"m14 6-6 6 6 6",next:"m10 6 6 6-6 6",down:"m6 9 6 6 6-6",
 side:"M4 4h16q1 0 1 1v14q0 1-1 1H4q-1 0-1-1V5q0-1 1-1M9 4v16",split:"M3 4h18v16H3zM12 4v16",stack:"M3 4h18v16H3zM12 4v16M12 12h9",
 maximize:"M4 10V4h6M14 4h6v6M20 14v6h-6M10 20H4v-6",minimize:"M10 4v6H4m16 0h-6V4M4 14h6v6m4 0v-6h6",
 settings:"M9 5V3h6v2l3 2 2-1 2 5-2 1v2l1 2-3 4-2-1-2 1-1 2H9l-1-3-2-1-2 1-2-5 2-2v-2L3 8l3-3 2 1z M15 12a3 3 0 1 1-6 0 3 3 0 1 1 6 0",
 search:"M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0m-2 5 6 6",filter:"M4 7h4m4 0h8M4 17h9m4 0h3M8 5h4v4H8zM13 15h4v4h-4z",
 folder:"M3 6a1 1 0 0 1 1-1h6l2 2h8q1 0 1 1v10a1 1 0 0 1-1 1H4q-1 0-1-1zM3 10h18",
 branch:"M6 3v12m3 3a3 3 0 1 1-6 0 3 3 0 1 1 6 0m11-12a3 3 0 1 1-6 0 3 3 0 1 1 6 0M17 9q0 8-8 8",
 doc:"M5 3h9l5 5v13H5zM14 3v5h5M9 12h6m-6 4h4",chat:"M5 4h14q2 0 2 2v10q0 2-2 2H9l-5 3v-3q-1 0-1-2V6q0-2 2-2zM7 9h10M7 13h6",
 review:"M9 5H5v16h14V5h-4M9 3h6v4H9zm-1 11 3 3 5-6",lock:"M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3m-4 4v3",
 team:"M14 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M3 20v-1q0-5 7-5t7 5v1m0-16q6 4 0 8m2 3q3 1 3 5",
 mem:"M3 6h18v11H3zM7 10v3m5-3v3m5-3v3M6 17v2m4-2v2m4-2v2m4-2v2",pc:"M3 4h18v13H3zM12 17v3m-4 0h8",
 terminal:"m5 6 6 6-6 6m8 0h6",send:"M12 20V4m-7 7 7-7 7 7",arrow:"M4 12h16m-6-6 6 6-6 6",check:"m5 12 5 5L20 6",
 pause:"M7 5v14M17 5v14",play:"M6 4v16l13-8z",refresh:"M20 9a8 8 0 1 0 0 6m0-12v6h-6",
 chart:"M5 20v-7m7 7V5m7 15V9",power:"M12 2v9M6 5a9 9 0 1 0 12 0",clock:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M12 7v5l4 2",
 compare:"M3 4h7v16H3zm11 0h7v16h-7M6 8h1m10 0h1M6 12h1m10 0h1",
 help:"M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0M9 9a3 3 0 1 1 5 2l-2 2v1m0 3h.01",
 me:"M16 8a4 4 0 1 1-8 0 4 4 0 1 1 8 0M5 20v-1q0-5 7-5t7 5v1",
 pi:"M12 2 21 7v10l-9 5-9-5V7zM3 7l9 5 9-5m-9 5v10M7.5 4.5l9 5",
 dev:"m8 6-6 6 6 6m8 0 6-6-6-6m-2-3-4 18",critic:"m4 7 8-4 8 4v10l-8 4-8-4zM8 12h8m-4-4v8",
 verify:"M12 2 4 5v7q0 6 8 10 8-4 8-10V5zm-4 10 3 3 5-6",
 claude:"M12 2v20M2 12h20M5 5l14 14M5 19 19 5M8 2.8l8 18.4M2.8 8l18.4 8M2.8 16l18.4-8M8 21.2l8-18.4",
 gemini:"M12 1C13.4 8.5 15.5 10.6 23 12 15.5 13.4 13.4 15.5 12 23 10.6 15.5 8.5 13.4 1 12 8.5 10.6 10.6 8.5 12 1Z"
}
const svg=(i,cls="")=>`<svg aria-hidden="true" class="${cls}" viewBox="0 0 24 24" stroke="currentColor" fill="${i==="gemini"?"currentColor":"none"}" stroke-width="${i==="claude"?2.4:1.65}" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[i]}"/></svg>`
const btn=(action,title,i="",cls="",attr="")=>`<button type="button" class="${cls}" data-do="${action}" ${attr}>${i?svg(i):""}${esc(title)}</button>`
const tool=(action,title,i,on=false,attr="")=>btn(action,"",i,"icon"+(on?" activeTool":""),`aria-label="${esc(title)}" title="${esc(title)}" ${attr}`)
const dot=c=>`<i class="dot ${c}"></i>`
const tag=(s,cls="")=>`<span class="pill ${cls}">${esc(s)}</span>`
const disabled=b=>b?"disabled":""
const stageText={writing:"PI 拟稿中",draft:"任务书待锁定",discuss:"讨论中",review:"方案待审核",revise:"需要修订",done:"已结束"}
const phase=["提出方法","独立评审","汇总修订","独立表决","人工审核"]
const description={
 pi:["课题负责人","拟定任务书，整合各方意见，提交一份方案。"],
 dev:["方法设计","在锁定的研究范围内，提出最小改进和验证方法。"],
 critic:["方法质疑","检查方法假设是否成立，寻找能推翻当前解释的反例。"],
 gemini:["方法质疑","检查对照和混杂因素，寻找现有数据能验证的替代解释。"],
 check:["独立核验","复核基线、评价指标、数据泄漏风险和停止条件。"]
}
const roles=["pi","dev","critic","gemini","check"]
const shortName=model=>model.replace(/^claude-/,"").replace(/^gemini-/,"Gemini ").replace(/^gpt-/,"GPT-")
 .replace("opus-5-5","Opus 5.5").replace("sonnet-5-5","Sonnet 5.5").replace(/-([a-z])([a-z]+)$/i,(_,c,rest)=>" "+c.toUpperCase()+rest).replace("helium","Helium")
const level=v=>({low:"Low",medium:"Medium",high:"High",xhigh:"XHigh",max:"Max"})[v]||v
const seat=(id,...tabs)=>({id,tabs:[id,...tabs]})
const narrow=matchMedia("(max-width:800px)")
const compact=matchMedia("(max-width:1080px)")
const dialog=$("dialog")
let state=null,p=null,prefs=null,preview=null,layout=[],focus=0,nav="projects",search=""
let busy=false,offline=false,stopped=false,key="",polling=false,composing=false,historyIds=[""],cursor=0,epoch=0
let drafts={topic:"",scope:""},notes=new Map(),positions=new Map(),savedLayouts=new Map(),solo=null
let sideHidden=compact.matches,toastTimer,dialogVersion,drag=null
const config=()=>p?p.team:prefs
const hybrid=()=>!!config()?.gemini
const secondReviewer=()=>hybrid()?"gemini":"check"
const comparing=()=>layout.length===2&&layout[0].id==="critic"&&layout[1].id===secondReviewer()
const members=()=>roles.filter(r=>config()?.[r])
const ready=()=>!!state.info.ready&&(!hybrid()||state.info.agy?.ready)
const who=r=>({pi:"Scout",dev:"Patch",critic:hybrid()?"Claude":"Maple",gemini:"Gemini",check:"Iris",me:"你",chat:"团队讨论",brief:"任务书",review:"方案审核"})[r]
const symbol=r=>svg(r==="critic"&&hybrid()?"claude":r==="check"?"verify":r==="brief"?"doc":r,"symbol "+(r==="critic"&&hybrid()?"claude":r))
const paneTitle=r=>r==="pi"?"Codex · PI":who(r)
const status=q=>q.paused?"已暂停":stageText[q.stage]
const jobs=r=>p?.queue.filter(j=>j.role===r)||[]
const running=r=>jobs(r).some(j=>j.running)&&!p?.paused
const agentState=r=>running(r)?"live":jobs(r).length?"warn":p?.votes[r]?"good":"muted"
const nameModel=t=>shortName(t.model)+" · "+level(t.effort)
const tone=s=>s==="支持"?"good":s==="阻断"?"bad":"warn"
const reviewed=()=>p&&["review","revise","done"].includes(p.stage)
const elapsed=n=>n<60?Math.floor(n)+"s":Math.floor(n/60)+"m "+(Math.floor(n)%60)+"s"
function timers(){
 for(const el of document.querySelectorAll("[data-started]"))el.textContent=elapsed(Math.max(0,Date.now()/1000-Number(el.dataset.started)))
}
const projectID=()=>p?.id||""
const activePane=()=>layout[focus]||layout[0]
const version=()=>p?{id:p.id,seq:p.seq,ticket:p.ticket,round:p.round}:{}
const pending=()=>state.projects.filter(q=>["draft","review","revise"].includes(q.stage))
const paneKey=(i,r)=>projectID()+"|"+i+"|"+r
function toast(s){
 clearTimeout(toastTimer)
 $("toast").textContent=s
 $("toast").hidden=false
 toastTimer=setTimeout(()=>$("toast").hidden=true,4100)
}
function updateFocus(i){
 focus=i
 document.querySelectorAll(".pane").forEach((el,j)=>el.classList.toggle("focused",j===focus))
}
function standardLayout(){
 focus=0;solo=null
 const second=secondReviewer()
 layout=narrow.matches?[p?seat("chat","critic",second,"brief","review"):seat("pi","critic",second)]:
   [p?seat("chat","brief","review"):seat("pi"),seat("critic"),seat(second)]
 document.documentElement.style.removeProperty("--width")
 document.documentElement.style.removeProperty("--height")
}
function navigate(id,i=focus,force=false){
 if(!id||(!members().includes(id)&&(!p||!["chat","brief","review"].includes(id))))return
 if(narrow.matches&&comparing()&&!["critic",secondReviewer()].includes(id))standardLayout()
 const found=layout.findIndex(t=>t.id===id)
 if((!force||(!p&&id==="pi"))&&!narrow.matches&&found>=0)i=found
 if(narrow.matches)i=comparing()&&found>=0?found:0
 const pane=layout[i]
 if(!pane.tabs.includes(id))pane.tabs.push(id)
 pane.id=id
 focus=i
 if(compact.matches)sideHidden=true
 render()
}
function addPane(id){
 if(!p&&id==="pi"&&layout.some(q=>q.id===id))return navigate(id)
 solo=null
 if(layout.length<3)layout.push(seat(id))
 else return navigate(id,2,true)
 focus=layout.length-1;render()
}
function closeTab(i,r){
 const pane=layout[i]
 pane.tabs=pane.tabs.filter(v=>v!==r)
 if(!pane.tabs.length){
   if(layout.length===1){standardLayout()}
   else{layout.splice(i,1);solo=null}
 }else if(pane.id===r)pane.id=pane.tabs[0]
 focus=Math.min(focus,layout.length-1)
 render()
}
function bar(){
 const info=state.info
 const provider=(title,ok)=>`<button class="provider" data-do="settings" title="${title} 登录状态">${dot(ok?"good":"warn")}${title}</button>`
 $("bar").innerHTML=`<div class="barSide">
  <img class="logo" src="/beagle.svg" alt=""><span class="brand">BeagleAgent</span>
  ${tool("side","切换侧栏","side")}${tool("back","上一个课题","back",false,disabled(cursor===0))}${tool("forward","下一个课题","next",false,disabled(cursor===historyIds.length-1))}
  <span class="divider"></span><div class="row crumb"><span>研究工作台</span>${svg("next")}<span class="cut">${esc(p?.title||"新课题")}</span></div>
  </div><div class="barSide">${provider("Codex",info.ready)}${provider("Antigravity",info.agy?.ready)}<span class="divider"></span>
  ${p&&p.stage!=="done"?btn(p.paused?"resume":"pause",p.paused?"继续":"暂停",p.paused?"play":"pause","small secondary"):""}
  ${btn("new","新建课题","plus","primary")}</div>`
 const compare=comparing()
 $("rail").innerHTML=tool("layout","恢复默认布局","stack",layout.length===3||(narrow.matches&&!compare))+tool("compare",narrow.matches?"上下对照评审":"并排对照评审","compare",compare)+tool("solo",solo?"还原分屏":"专注当前面板",solo?"minimize":"maximize",!!solo)+
  '<div class="hr"></div>'+tool("open:chat","团队讨论","chat",false,disabled(!p))+tool("open:brief","查看任务书","doc",false,disabled(!p))+tool("open:review","查看方案与表决","review",false,disabled(!p))+
  '<div class="grow"></div>'+tool("models","团队模型","team")+tool("usage","调用用量","chart")+tool("help","工作台帮助","help")
 $("status").innerHTML=`<div class="row">${svg("pc")}<span>Windows 本机</span><span class="divider"></span>${svg("mem")}仅内存<span class="statusExtra"> · 不存本地日志</span></div>
  <div class="row">${offline?'<span class="warn">连接中断</span>':""}${p?`<span class="statusExtra mono">R${String(p.round).padStart(2,"0")}</span>${esc(status(p))}<span class="divider"></span>`:""}
  ${btn("usage",(p?.calls||0)+" 次调用","chart")}<span class="statusExtra metric">${((p?.usage.input_tokens||0)+(p?.usage.output_tokens||0)).toLocaleString()} tokens</span><span class="divider"></span>${btn("settings","仅订阅","lock")}</div>`
}
function sidebar(){
 const top=(id,t,n)=>`<button data-do="nav:${id}" class="${nav===id?"on":""}">${t}${n!==undefined?`<span class="count ${id==="queue"&&n?"hot":""}">${n}</span>`:""}</button>`
 $("nav").innerHTML=`<div class="navTabs">${top("projects","课题")}${top("people","成员",members().length)}${top("queue","待审",pending().length)}</div>
 <div class="search"><label>${svg("search")}<input id="filter" type="search" autocomplete="off" aria-label="搜索课题或成员" placeholder="搜索课题或成员" value="${esc(search)}"></label>${tool("new","添加课题","plus")}</div>
 <div class="navContent" id="tree"></div><div class="navBottom">
 ${btn("models","团队与模型","filter","navItem")}${btn("settings","连接与设置","settings","navItem")}</div>`
 tree()
}
function tree(){
 const match=s=>s.toLowerCase().includes(search.trim().toLowerCase())
 const queue=nav==="queue"
 const list=(queue?pending():state.projects).filter(q=>match(q.title))
 let html=""
 if(nav!=="people"){
   html+=`<div class="spread sectionTitle"><span>${queue?"等待你的审核":"本次会话"}</span>${queue?"":tool("new","创建研究课题","plus")}</div>`
   if(!queue&&(!p||drafts.topic)&&match("新课题"+drafts.topic))html+=`<button class="navItem ${p?"":"on"}" data-do="new">${svg("folder")}<span class="cut grow">${esc(drafts.topic.split("\n")[0]||"新课题")}</span>${dot("accent")}</button>`
   for(const q of list){
     const active=q.id===projectID()
     html+=`<button class="navItem ${active?"on":""}" data-do="switch:${q.id}" title="${esc(q.title)}">${svg("folder")}<span class="cut grow">${esc(q.title)}<small>${status(q)}</small></span>${dot(q.paused?"warn":q.stage==="done"?"good":"accent")}</button>`
     if(active&&!queue)html+=`<div class="navGroup">${btn("open:chat","团队讨论","chat","navItem")}${btn("open:brief","任务书",p.stage==="draft"?"doc":"lock","navItem")}${btn("open:review","方案审核","review","navItem")}</div>`
   }
   if(!list.length&&(queue||search))html+=`<p class="navHelp">${search?"没有匹配的课题。":"暂无待审课题。"}</p>`
 }
 if(!queue){
   html+=`<div class="spread sectionTitle"><span>${hybrid()?"混合研究团队":"Codex 团队"}</span>${tool("models","配置模型","filter")}</div>`
   for(const r of members()){
     const t=config()[r],sub=nameModel(t)
     if(!match(who(r)+sub+description[r][0]))continue
     html+=`<button class="navItem person ${activePane().id===r?"on":""}" data-do="open:${r}" title="${esc(sub)}">
     ${symbol(r)}<span class="grow cut">${who(r)} <span class="muted tiny">· ${r==="pi"?"PI":description[r][0]}</span><small>${running(r)?esc(jobs(r)[0].task)+"中":esc(sub)}</small></span>
     ${p?.votes[r]?tag(p.votes[r].stance,tone(p.votes[r].stance)):dot(agentState(r))}</button>`
   }
 }
 $("tree").innerHTML=html
}
function banner(){
 const box=$("banner")
 box.className=""
 box.innerHTML=""
 if(offline)box.innerHTML="与本机工作台的连接中断，正在重连…"
 else if(p?.paused)box.innerHTML=`<span>${esc(p.issue||"已暂停。继续时只会重新请求未完成的发言。")}</span>${btn("resume","继续","play","secondary small")}`
 else if(!p&&!ready())box.innerHTML=`<span>${esc(state.info.error||state.info.agy?.error||"请检查团队模型和登录状态。")}</span>${btn("settings","检查连接","refresh","secondary small")}`
 else if(p&&p.stage!=="done"){
   box.className="action"
   const ask=p.stage==="draft",review=reviewed()
   const text=p.stage==="writing"?"Scout 正在拟定任务书":ask?"请核对任务书、研究边界和停止条件":review?(p.stage==="review"?"方案和表决已齐，等待你审核":"意见尚未达成一致，请查看分歧"):phase[p.step]
   const list=p.queue.filter(j=>j.running).map(j=>who(j.role)).join(" · ")
   box.innerHTML=`<span class="row cut">${dot(p.queue.length?"live":"accent")}<span class="cut">R${String(p.round).padStart(2,"0")}　${text}${list?"　"+list:""}</span></span>${ask?btn("edit","审核任务书","doc","primary small"):review?btn("open:review","审核方案","review","primary small"):btn("open:chat","查看讨论","chat","small")}`
 }
}
function form(){
 const pi=config().pi
 return `<div class="start">
   <div class="row startLogo">${symbol("pi")}<span>Codex CLI</span><span class="muted">/</span><span>Scout · PI</span></div>
   <h1>新建研究课题</h1>
   <p class="muted lead">先由 PI 拟定任务书。你确认并锁定后，团队才会讨论方法。</p>
   <div class="editor">
   <label class="question">研究问题<textarea id="topic" autocomplete="off" spellcheck="false" maxlength="2400" placeholder="你想解决什么问题？&#10;例如，如何用现有数据降低跨区域预测的系统偏差？">${esc(drafts.topic)}</textarea></label>
   <label class="question scope">研究边界 <span class="muted">选填</span><textarea id="scope" autocomplete="off" spellcheck="false" maxlength="3000" placeholder="已有方法、基线、评价指标、停止条件，或明确不能做的实验…">${esc(drafts.scope)}</textarea></label>
   <div class="spread submitRow">
     ${btn("models",pi?nameModel(pi):"选择模型","filter","small quiet")}
     <button data-do="create" class="primary" ${disabled(!ready()||busy)}>请 PI 拟定任务书 ${svg("arrow")}</button>
   </div></div>
   <div class="spread summaryRow"><button data-do="models" class="row small quiet">${svg("team")}${hybrid()?"混合团队 · 5 人":"Codex 团队 · 4 人"}${svg("down")}</button><span class="hint mono">Ctrl + Enter</span>
    <button class="small quiet narrowCompare" data-do="compare">${svg("compare")}对照评审</button></div>
   ${hybrid()?`<div class="narrowModels">${["critic","gemini"].map(r=>`<button class="small" data-do="open:${r}">${symbol(r)}<span class="cut">${esc(nameModel(config()[r]))}</span></button>`).join("")}</div>`:""}
   <p class="hint privacy">${svg("lock")} ${hybrid()?"拟稿由 OpenAI 处理。Claude 和 Gemini 的讨论材料会发给 Google Antigravity。":"本课题仅交给 OpenAI 处理。"}只讨论，不执行实验。</p>
 </div>`
}
function roleIntro(r){
 const t=config()[r],left=jobs(r),v=p?.votes[r]
 const provider=(r==="gemini"||(hybrid()&&r==="critic"))?"Antigravity":"Codex"
 const ok=provider==="Codex"?state.info.ready:state.info.agy?.ready
 const label=!ok?"请检查登录":p?.paused?"已暂停":running(r)?left[0].task+"中":left.length?"排队中":v?v.stance:
   !p||["writing","draft"].includes(p.stage)?"等待锁定":p.stage==="done"?"已结束":"待命"
 const head=shortName(t.model)
 return `<div class="intro ${r}">
 <div class="spread"><div class="row">${symbol(r)}<h2 class="cut">${r==="critic"&&hybrid()?"Claude ":""}${esc(head)}</h2>${tag(level(t.effort))}</div>
 <button class="quiet small" data-do="models" title="查看团队与模型">${provider}${svg("down")}</button></div>
 <div class="row duty"><span class="mono">${svg("terminal")}</span>${description[r][0]}<span class="muted">·</span>${who(r)}</div>
 <p>${description[r][1]}</p>
 <div class="row caption">${dot(running(r)?"live":v?tone(v.stance):ok?"muted":"warn")}${label}</div>
 </div>`
}
function article(m){
 const meta=m.usage?`<div class="messageMeta">${esc(nameModel(m))} · ${m.seconds}s · ${((m.usage.input_tokens||0)+(m.usage.output_tokens||0)).toLocaleString()} tokens</div>`:""
 return `<article class="message ${m.role}"><div class="author">${symbol(m.role)}<strong>${who(m.role)}</strong>
 <span class="muted">${esc(m.label)}</span>${m.stance?tag(m.stance,tone(m.stance)):""}
 <span class="grow"></span><time title="${esc(m.model||"")}">R${String(m.round).padStart(2,"0")} · ${new Date(m.at*1000).toLocaleTimeString("zh-CN",{hour:"2-digit",minute:"2-digit",hour12:false})}</time></div>
 <div class="text">${esc(m.text)}</div>${meta}</article>`
}
function transcript(id){
 const all=id==="chat"
 let html=all?"":roleIntro(id)
 if(!p)return html
 const messages=p.messages.filter(m=>all||m.role===id||(m.role==="me"&&m.label==="补充"&&
  (m.text.toLowerCase().includes("@"+who(id).toLowerCase())||m.text.toLowerCase().includes("@all")||id==="pi")))
 html+=messages.map(article).join("")
 if(!p.paused){
   for(const j of p.queue.filter(j=>all||j.role===id))html+=`<div class="row processing">${dot(j.running?"live":"muted")}${who(j.role)} · ${j.task}${j.running?"中…":"排队中"}${j.running&&j.started?`<span class="mono" data-started="${j.started}"></span>`:""}</div>`
 }
 return html
}
function composer(id,i){
 if(!p||p.stage==="done")return ""
 const to=id==="chat"?"团队":who(id)
 const hint=id==="chat"?"加入讨论，用 @ 点名成员…":"向 "+to+" 提问…"
 return `<div class="composer"><textarea id="say${i}" data-note="${id}" autocomplete="off" spellcheck="false" maxlength="2000" rows="1" aria-label="向${to}发言" placeholder="${hint}">${esc(notes.get(projectID()+id))}</textarea>
 <div class="spread"><button class="small quiet" data-do="mention:${i}">@ ${to}</button><div class="row"><span class="hint mono">Ctrl + Enter</span>
 <button class="send" title="发送" aria-label="发送给${to}" data-do="send:${i}" ${disabled(busy||p.paused)}>${svg("send")}</button></div></div></div>`
}
function docBlock(title,s){
 return `<h3>${esc(title)}</h3><div class="text">${esc(s)}</div>`
}
function brief(){
 const draft=p.stage==="draft"
 return `<div class="document"><div class="spread"><h2>总任务书</h2>${tag(draft?"待锁定":p.stage==="writing"?"拟稿中":p.stage==="done"&&!p.proposal?"未锁定":"已锁定",draft?"warn":"good")}</div>
 ${docBlock("研究问题",p.topic)}${p.scope?docBlock("范围与约束",p.scope):""}
 ${docBlock(draft?"PI 草案":"任务书内容",p.brief||"正在拟定…")}
 ${draft?`<div class="cluster">${btn("edit","编辑并锁定","lock","primary")}${btn("end","结束讨论","","quiet")}</div>`:""}</div>`
}
function review(){
 if(!p.proposal)return `<div class="document"><h2>方案审核</h2><p class="muted">${p.decision||"等 PI 汇总出唯一方案后，可在这里查看完整表决与分歧。"}</p>${btn("open:chat","查看讨论","chat","secondary")}</div>`
 const voters=members().filter(r=>r!=="pi"),votes=Object.values(p.votes)
 const voteRows=voters.map(r=>{
   const v=p.votes[r]
   return `<div class="vote"><div class="author">${symbol(r)}<b>${who(r)}</b>${tag(v?v.stance:"等待表决",v?tone(v.stance):"muted")}</div>${v?`<div class="text">${esc(v.text)}</div>`:""}</div>`
 }).join("")
 const locked=p.paused||p.queue.length>0||busy
 return `<div class="document"><div class="spread"><h2>待审方案 · R${String(p.round).padStart(2,"0")}</h2>${tag(status(p))}</div>
  <div class="text">${esc(p.proposal)}</div>
  <h3>独立表决　${votes.length} / ${voters.length}</h3>${voteRows}
  ${p.decision?docBlock("你的决定",p.decision):""}
  ${p.stage==="revise"?'<p class="warn">存在阻断或多份保留意见，需要修订后重新评审。</p>':""}
  ${["review","revise"].includes(p.stage)?`<div class="cluster">
   ${p.stage==="review"?btn("approve","采纳方案","check","primary",disabled(locked)):""}
   ${btn("revise","退回修订","refresh","secondary",disabled(locked))}${btn("end","结束讨论","","quiet",disabled(locked))}
   </div><p class="hint">采纳只记录你的决定。不会启动实验。</p>`:""}
  ${p.history.map(h=>`<details><summary>第 ${h.round} 轮方案和退回原因</summary>${docBlock("原方案",h.proposal)}${Object.entries(h.votes).map(([r,v])=>docBlock(who(r)+" · "+v.stance,v.text)).join("")}${docBlock("退回原因",h.note)}</details>`).join("")}</div>`
}
function paintPane(i){
 const node=$("abc"[i]),pane=layout[i]
 if(!pane){node.innerHTML="";return}
 const id=pane.id
 const tabs=pane.tabs.map(r=>`<div class="tab ${r===id?"on":""}">
  <button class="tabName" data-do="tab:${i}:${r}" aria-pressed="${r===id}">${symbol(r)}${paneTitle(r)}${running(r)?dot("live"):""}</button>
  ${tool("closeTab:"+i+":"+r,"关闭 "+paneTitle(r),"close")}</div>`).join("")
 const content=!p&&id==="pi"?form():id==="brief"?brief():id==="review"?review():transcript(id)
 const foot=id==="brief"||id==="review"?"":composer(id,i)
 node.innerHTML=`<div class="paneHead"><div class="tabs">${tabs}</div>
  ${tool("add:"+i,"打开标签页","plus")}<div class="grow"></div>
  <div class="tools">${tool("split:"+i,"拆分面板","split",false,disabled(layout.length>=3||narrow.matches))}
  ${tool("solo:"+i,solo?"还原面板":"放大面板",solo?"minimize":"maximize")}</div></div>
  <div class="paneBody" data-pos="${paneKey(i,id)}">${content}</div><div class="paneFoot">${foot}</div>`
 const scroller=node.querySelector(".paneBody"),prev=positions.get(scroller.dataset.pos)
 scroller.scrollTop=prev!=null?prev:p&&!["brief","review"].includes(id)?scroller.scrollHeight:0
 const strip=node.querySelector(".tabs"),active=strip.querySelector(".on")
 strip.scrollLeft=Math.max(0,active.offsetLeft+active.offsetWidth-strip.clientWidth)
}
function render(){
 if(!state||stopped)return
 const old=document.activeElement
 const caret=old?.matches("textarea,input")?[old.id,old.selectionStart,old.selectionEnd,old.scrollTop]:null
 const sc=$("tree")?.scrollTop||0
 document.querySelectorAll(".paneBody").forEach(el=>{
   const atEnd=el.scrollHeight-el.clientHeight-el.scrollTop<28
   positions.set(el.dataset.pos,atEnd?null:el.scrollTop)
 })
 document.body.classList.toggle("noSide",sideHidden)
 $("stage").dataset.count=layout.length
 const vertical=narrow.matches&&comparing()
 $("stage").classList.toggle("vertical",vertical)
 const handle=$("stage").querySelector(".handle")
 handle.setAttribute("aria-orientation",vertical?"horizontal":"vertical")
 handle.setAttribute("aria-label",vertical?"调整评审高度":"左右分屏")
 bar();sidebar();banner()
 $("tree").scrollTop=sc
 for(let i=0;i<3;i++)paintPane(i)
 timers()
 updateFocus(focus)
 if(caret&&$(caret[0])&&!dialog.open){
   const el=$(caret[0])
   el.focus({preventScroll:true});el.setSelectionRange(caret[1],caret[2]);el.scrollTop=caret[3]
 }
}
function popup(title,html){
 dialogVersion={...version(),rev:state?.rev}
 dialog.innerHTML=`<div class="spread modalHead"><h2 id="dialog-title">${esc(title)}</h2>${tool("close","关闭","close")}</div>
  <div class="modalBody">${html}<div id="problem" role="alert"></div></div>`
 if(!dialog.open)dialog.showModal()
 dialog.scrollTop=0
}
function closeModal(){
 dialog.close()
 dialog.replaceChildren()
}
const actions=(...items)=>'<div class="cluster actions">'+items.join("")+'</div>'
const field=(id,label,n,max,text="")=>`<label class="field">${esc(label)}<textarea autocomplete="off" spellcheck="false" id="${id}" rows="${n}" maxlength="${max}">${esc(text)}</textarea></label>`
const cancel=()=>btn("close","取消","","quiet")
function choosePane(i,split=false){
 const list=[...(p?["chat","brief","review"]:[]),...members()]
 popup(split?"拆分面板":"打开标签页",list.map(r=>`<button class="navItem" data-do="${split?"addPane":"tab"}:${i}:${r}">${symbol(r)}${paneTitle(r)}<span class="grow"></span><span class="muted">${config()[r]?esc(nameModel(config()[r])):""}</span></button>`).join(""))
}
function settings(){
 const details=(name,x)=>`<div class="spread service"><div><b>${name}</b><div class="hint mono">${esc(x?.version||x?.error||"未连接")}</div></div>${tag(x?.ready?"已登录":"未就绪",x?.ready?"good":"warn")}</div>`
 popup("连接与设置",details("Codex CLI · ChatGPT",state.info)+details("Antigravity CLI · Google",state.info.agy)+
 `<p>混合团队通过 Google Antigravity 使用 Claude 和 Gemini。不会读取 Claude Code 的登录信息。</p>
 <p>不使用 API Key，Antigravity 额外点数已关闭。实际可用额度以各账户为准。请求失败会暂停。</p>
 <p>课题和消息只保留在工作台进程的内存中。关闭网页不影响正在进行的讨论。退出服务将清空全部课题与离线示例。</p>`+
 actions(btn("check","重新检测","refresh","secondary"),btn("shutdown","退出工作台","power","quiet")))
}
function modelDialog(){
 const locked=!!p
 const group=!!preview.gemini
 const options=(items,cur,display)=>items.map(x=>`<option value="${esc(x)}" ${x===cur?"selected":""}>${esc(display(x))}</option>`).join("")
 const rows=roles.filter(r=>preview[r]).map(r=>{
   const t=preview[r],fixed=["pi","check"].includes(r)
   const prefix=group&&r==="gemini"?"gemini-":group&&r==="critic"?"claude-":"gpt-"
   const models=Object.keys(state.info.models).filter(m=>m.startsWith(prefix))
   const list=state.info.models[t.model]||[t.effort]
   const name=r==="critic"?(group?"Claude":"Maple"):who(r)
   return `<div class="modelRow"><div class="row">${symbol(r)}<span>${name}<small>${description[r][0]}</small></span></div>
    <select data-model="${r}" aria-label="${name} 模型" ${disabled(locked)}>${options(models,t.model,shortName)}</select>
    <select data-effort="${r}" aria-label="${name} 推理档位" ${disabled(locked||fixed)}>${options(list,t.effort,level)}</select></div>`
 }).join("")
 popup("团队与模型",`<div class="switcher">
 ${btn("mode:hybrid","混合团队 · 5 人","",""+(group?"on":""),disabled(locked||!state.defaults.gemini))}
 ${btn("mode:codex","仅 Codex · 4 人","",group?"":"on",disabled(locked))}</div>
 <div class="modelList">${rows}</div>
 <p>PI 与独立核验使用所选模型的最高可用档，最高 Max。${group?"Claude 和 Gemini 分别通过 Google Antigravity 评审。":"只有 Codex 参与本课题。"}</p>
 <p>${locked?"讨论中的团队已锁定。新建课题可重新选择。":"候选范围来自本机 CLI 目录和已核对的 Antigravity 型号。模型实际权限以调用时为准。不可用时暂停，不自动替换。"}</p>
 ${locked?actions(btn("close","知道了","","secondary")):actions(cancel(),btn("applyModels","应用到新课题","check","primary"))}`)
}
function usage(){
 const u=p?.usage||{}
 popup("调用用量",`<div class="counters">${[["已完成调用",p?.calls],["输入 tokens",u.input_tokens],["输出 tokens",u.output_tokens],["缓存输入",u.cached_input_tokens]].map(([k,v])=>`<div><span class="hint">${k}</span><b class="metric">${(v||0).toLocaleString()}</b></div>`).join("")}</div>
  ${members().map(r=>`<div class="spread service"><span class="row">${symbol(r)}${who(r)}</span><span class="hint">${esc(nameModel(config()[r]))}</span><b>${p?.messages.filter(m=>m.role===r).length||0} 次</b></div>`).join("")}
  <p>拟稿 1 次，每轮讨论 ${hybrid()?9:7} 次。点名提问另计。用量只统计完整返回的发言，不代表计费金额或剩余订阅额度。</p>`)
}
function help(){
 popup("工作台操作",`<p>点击成员切换到对应标签，点击面板上的加号打开更多标签。拖动分隔线改变宽高，双击恢复默认比例。</p>
 <p>右侧工具栏可以恢复默认布局、并排对照两位评审或放大当前面板。小窗口可从侧栏选择成员。</p>
 <p>按 Ctrl + Enter 提交当前输入。群聊默认由 PI 回复，输入 @Claude、@Gemini 或 @all 点名。每位被点名的成员都会消耗一次订阅调用。</p>
 <p>PI 先拟稿。你确认任务书后，团队才开始讨论并独立表决。遇到阻断或两份以上保留意见需要修订。采纳不会启动实验。</p>`)
}
function confirmAction(action){
 if(action==="edit"){
   popup("审核并锁定任务书",field("draft","确认目标、范围、基线、停止条件，补全待确认项",13,6000,notes.get(p.id+"draft")??p.brief)+
   `<p>${hybrid()?"锁定后，讨论材料将由 OpenAI 和 Google Antigravity 处理。":"锁定后，讨论材料将由 OpenAI 处理。"}本轮将发起 ${hybrid()?9:7} 次订阅调用。锁定后不能改动研究范围。</p>`+
   actions(cancel(),btn("lock","锁定并开始讨论","lock","primary",disabled(p.paused||p.queue.length))))
 }else if(action==="approve"){
   const dissent=members().filter(r=>p.votes[r]&&p.votes[r].stance!=="支持")
   popup("采纳本轮方案",docBlock("第 "+p.round+" 轮",p.proposal)+dissent.map(r=>docBlock(who(r)+" · "+p.votes[r].stance,p.votes[r].text)).join("")+
    "<p>确认后本轮结束。只记录采纳决定，不执行实验。</p>"+actions(cancel(),btn("confirm:approve","确认采纳","check","primary")))
 }else if(action==="revise"){
   popup("退回修订",field("revision","哪些问题还没解决？",6,2000,notes.get(p.id+"revision"))+
   "<p>团队将围绕同一份锁定任务书重新讨论并独立表决。</p>"+actions(cancel(),btn("confirm:revise","提交修订要求","refresh","primary")))
 }else if(action==="end"){
   popup("结束讨论","<p>结束后，当前课题仅供查看，未采纳的方案不会执行。</p>"+actions(cancel(),btn("confirm:end","确认结束","","danger")))
 }else if(action==="shutdown"){
   popup("退出工作台",`<p>停止所有正在进行的调用，清空内存中的 ${state.projects.length} 个课题和离线示例。此操作不能撤销。</p>`+actions(cancel(),btn("confirm:shutdown","清空内存并退出","power","danger")))
 }
}
async function api(path,body){
 const res=await fetch(path,{method:body?"POST":"GET",cache:"no-store",credentials:"omit",
   headers:{"Content-Type":"application/json","X-Beagle":"workspace","X-Access":key},body:body?JSON.stringify(body):undefined})
 if(res.status===403){
   if(!$("access"))popup("连接工作台",'<input class="fill" type="password" autocomplete="off" id="access" aria-label="访问口令" placeholder="输入当前服务的访问口令">'+actions(btn("access","连接","","primary")))
   throw new Error("请输入有效的访问口令。")
 }
 const data=await res.json()
 if(!res.ok)throw new Error(data.error||"请求未完成。")
 return data
}
function receive(data,record=true){
 const old=projectID(),id=data.project?.id||""
 if(state&&old!==id)savedLayouts.set(old,{layout:copy(layout),focus,solo,narrow:narrow.matches})
 const initial=!state
 state=data;p=data.project
 if(!prefs||!Object.keys(prefs).length)prefs=copy(state.defaults)
 if(initial||old!==id){
   if(record&&historyIds[cursor]!==id){
     historyIds.splice(cursor+1);historyIds.push(id);cursor++
   }
   const saved=savedLayouts.get(id)
   if(saved&&saved.narrow===narrow.matches){layout=saved.layout;focus=saved.focus;solo=saved.solo}
   else standardLayout()
   if(!p&&!members().length)layout=[seat("pi")]
   search=""
   if(compact.matches)sideHidden=true
 }
 render()
}
async function load(id=projectID(),record=true,light=false){
 if(stopped||busy||(light&&(polling||drag||composing||dialog.open||$("access"))))return
 const token=light?epoch:++epoch
 polling=true
 try{
   const path="/room?id="+encodeURIComponent(id)+(light&&state?"&rev="+encodeURIComponent(state.rev):"")
   const data=await api(path)
   if(token!==epoch||stopped)return
   const wasOffline=offline
   offline=false
   if(!data.unchanged){
   if(!state&&data.projects.length&&!id)return await load(data.projects[0].id)
     receive(data,record)
   }else if(wasOffline)render()
 }catch(err){
   if(token!==epoch)return
   if($("access")){$("problem").textContent=err.message;return}
   offline=true
   if(state)banner()
   else $("status").textContent="正在等待本机工作台启动…"
 }finally{polling=false}
}
function fail(msg){
 if(dialog.open&&$("problem"))$("problem").textContent=msg
 else toast(msg)
}
async function act(action,extra={},frozen=false){
 if(busy||stopped)return
 const args={action,...(frozen?dialogVersion:version()),...extra}
 busy=true;epoch++
 if(dialog.open)dialog.querySelectorAll("button").forEach(b=>{if(!b.disabled){b.disabled=true;b.dataset.wait=""}})
 try{
   const data=await api("/talk",args)
   if(data.exiting){channel?.postMessage("exit");return goodbye()}
   if(action==="create"){
     drafts={topic:"",scope:""}
     nav="projects"
   }
   if(action==="lock")notes.delete(p.id+"draft")
   if(action==="revise")notes.delete(p.id+"revision")
   if(dialog.open)closeModal()
   offline=false
   busy=false
   receive(data)
   if(action==="lock"||action==="revise")navigate("chat",0,true)
   if(action==="check")settings()
   return true
 }catch(err){
   fail(err instanceof TypeError?"请求中断。请核对当前进度后再操作。":err.message)
   return false
 }finally{
   busy=false
   dialog.querySelectorAll("[data-wait]").forEach(b=>{b.disabled=false;delete b.dataset.wait})
 }
}
const channel=typeof BroadcastChannel==="function"?new BroadcastChannel("beagle-live"):null
if(channel)channel.onmessage=e=>{if(e.data==="exit")goodbye()}
function goodbye(){
 stopped=true
 closeModal()
 p=state=prefs=preview=null;notes.clear();positions.clear();drafts={};savedLayouts.clear();key=""
 document.body.innerHTML='<main class="bye"><img src="/beagle.svg" alt="" class="logo"><h2>工作台已退出</h2><p>本次会话已结束。重新启动 BeagleAgent 即可创建新课题。</p></main>'
}
function splitOrRestore(i){
 if(solo){layout=solo.layout;focus=solo.focus;solo=null}
 else if(layout.length>1){
   solo={layout,focus:i};layout=[copy(layout[i])];focus=0
 }else standardLayout()
 render()
}
async function submitMessage(i){
 const r=layout[i].id,el=$("say"+i),text=el.value.trim(),k=p.id+r
 if(!text){el.focus();return}
 const prefix=r==="chat"||text.toLowerCase().includes("@"+who(r).toLowerCase())?"":"@"+who(r)+" "
 if(text.length+prefix.length>2000)return toast("请缩短消息，含成员名最多 2000 字。")
 if(await act("say",{text:prefix+text})){
   if(notes.get(k)?.trim()===text)notes.delete(k)
   render()
 }
}
async function trigger(value){
 const [cmd,arg,more]=value.split(":"),i=Number(arg)
 if(busy||stopped)return
 if(cmd==="close")return closeModal()
 if(cmd==="access"){
   key=$("access").value
   closeModal();return load()
 }
 if(!state)return
 if(cmd==="nav"){nav=arg;search="";sidebar()}
 if(cmd==="side"){sideHidden=!sideHidden;render()}
 if(cmd==="new"){
   if(p)await load("")
   else {standardLayout();render()}
   if(compact.matches)sideHidden=true
   navigate("pi",0,true);$("topic")?.focus()
 }
 if(cmd==="switch"){
   const queue=nav==="queue"
   await load(arg)
   if(p?.id===arg&&queue)navigate(p.stage==="draft"?"brief":"review",0,true)
 }
 if(cmd==="back"||cmd==="forward"){
   const n=cursor+(cmd==="back"?-1:1)
   if(n>=0&&n<historyIds.length){cursor=n;await load(historyIds[n],false)}
 }
 if(cmd==="open")navigate(arg,["chat","brief","review"].includes(arg)?0:focus)
 if(cmd==="layout"){standardLayout();render()}
 if(cmd==="compare"){
   if(comparing()){standardLayout();return render()}
   solo=null;layout=[seat("critic"),seat(secondReviewer())];focus=0
   document.documentElement.style.setProperty("--height","50%")
   document.documentElement.style.setProperty("--width","50%");render()
 }
 if(cmd==="solo")splitOrRestore(arg===undefined?focus:i)
 if(cmd==="add"||cmd==="split")choosePane(i,cmd==="split")
 if(cmd==="tab"||cmd==="addPane"){
   if(dialog.open)closeModal()
   if(cmd==="tab")navigate(more,i,true)
   else addPane(more)
 }
 if(cmd==="closeTab")closeTab(i,more)
 if(cmd==="settings")settings()
 if(cmd==="usage")usage()
 if(cmd==="help")help()
 if(cmd==="models"){preview=copy(config());modelDialog()}
 if(cmd==="mode"){preview=copy(arg==="hybrid"?state.defaults:state.codex_team);modelDialog()}
 if(cmd==="applyModels"){
   prefs=preview;closeModal();standardLayout();render()
 }
 if(cmd==="create"){
   if(!drafts.topic.trim()){$("topic")?.focus();return toast("先写下你想讨论的研究问题。")}
   if(!ready())return settings()
   return act("create",{topic:drafts.topic.trim(),scope:drafts.scope.trim(),team:prefs})
 }
 if(cmd==="mention"){
   const el=$("say"+i)
   if(el.dataset.note!=="chat"){
     el.focus()
     return toast("在成员面板发言会自动点名 "+who(el.dataset.note)+"。")
   }
   popup("点名成员",[...members(),"all"].map(r=>btn("selectMention:"+i+":"+r,r==="all"?"@all · 每位成员各回应一次":"@"+who(r),"","navItem")).join(""))
 }
 if(cmd==="selectMention"){
   closeModal()
   const el=$("say"+i)
   el.value+="@"+(more==="all"?"all":who(more))+" "
   el.dispatchEvent(new Event("input",{bubbles:true}));el.focus()
 }
 if(cmd==="send")return submitMessage(i)
 if(["pause","resume","check"].includes(cmd))return act(cmd)
 if(["approve","revise","edit","end","shutdown"].includes(cmd))confirmAction(cmd)
 if(cmd==="confirm")return act(arg,arg==="revise"?{text:$("revision").value.trim()}:{},true)
 if(cmd==="lock")return act("lock",{brief:$("draft").value.trim()},true)
}
document.addEventListener("click",e=>{
 const b=e.target.closest("[data-do]")
 if(b&&!b.disabled)trigger(b.dataset.do).catch(()=>fail("操作未完成，请重新检查当前状态。"))
})
document.addEventListener("input",e=>{
 const el=e.target
 if(el.id==="filter"){search=el.value;tree()}
 if(el.id==="topic"||el.id==="scope")drafts[el.id]=el.value
 if(el.dataset.note)notes.set(projectID()+el.dataset.note,el.value)
 if(el.id==="revision"||el.id==="draft")notes.set(projectID()+el.id,el.value)
})
document.addEventListener("compositionstart",()=>composing=true)
document.addEventListener("compositionend",()=>composing=false)
document.addEventListener("change",e=>{
 const el=e.target,r=el.dataset.model
 if(r){
   const levels=state.info.models[el.value]
   preview[r]={model:el.value,effort:levels[levels.length-1]}
   modelDialog()
 }
 if(el.dataset.effort)preview[el.dataset.effort].effort=el.value
})
document.addEventListener("keydown",e=>{
 if(stopped||e.isComposing)return
 const el=e.target
 if(dialog.open){
   if(el.id==="access"&&e.key==="Enter")trigger("access")
   return
 }
 if(e.key==="Escape"&&compact.matches&&!sideHidden){sideHidden=true;render()}
 if(e.key==="Enter"&&(e.ctrlKey||e.metaKey)){
   if(el.dataset.note||el.id==="scope"||el.id==="topic"){
     e.preventDefault();trigger(el.dataset.note?"send:"+el.id.slice(-1):"create")
   }
 }
 if(el.dataset.handle&&e.key.startsWith("Arrow")){
   e.preventDefault()
   const axis=handleAxis(el),r=el.getBoundingClientRect()
   size(axis,(axis==="height"?r.y:r.x)+(["ArrowLeft","ArrowUp"].includes(e.key)?-20:20))
 }
})
function handleAxis(handle){
 return handle.dataset.handle==="width"&&narrow.matches&&comparing()?"height":handle.dataset.handle
}
function size(which,n){
 const root=document.documentElement.style
 const clamp=(v,min,max)=>Math.max(min,Math.min(v,max))
 if(which==="side")return root.setProperty("--side",clamp(n,194,Math.min(370,window.innerWidth*.32))+"px")
 const r=$(which==="height"&&!narrow.matches?"right":"stage").getBoundingClientRect()
 const v=which==="height"?(n-r.top)/r.height:(n-r.left)/r.width
 const min=which==="height"?Math.min(.45,180/r.height):Math.min(.44,300/r.width)
 root.setProperty("--"+which,clamp(v,min,1-min)*100+"%")
}
document.addEventListener("pointerdown",e=>{
 const el=e.target.closest("[data-handle]")
 const pane=e.target.closest(".pane")
 if(pane&&focus!=="abc".indexOf(pane.id)){
   updateFocus("abc".indexOf(pane.id))
   if($("tree"))tree()
 }
 if(!el||e.button!==0)return
 el.setPointerCapture(e.pointerId)
 drag=el
 el.classList.add("pressed")
 document.body.classList.add("resize")
 if(handleAxis(el)==="height")document.body.classList.add("resizeY")
})
document.addEventListener("pointermove",e=>{
 if(drag)size(handleAxis(drag),handleAxis(drag)==="height"?e.clientY:e.clientX)
})
function releaseDrag(){
 if(drag)drag.classList.remove("pressed")
 drag=null;document.body.classList.remove("resize","resizeY")
}
document.addEventListener("pointerup",releaseDrag)
document.addEventListener("pointercancel",releaseDrag)
document.addEventListener("dblclick",e=>{
 const k=e.target.dataset.handle
 if(k)document.documentElement.style.removeProperty("--"+handleAxis(e.target))
})
compact.addEventListener("change",()=>{sideHidden=compact.matches;render()})
narrow.addEventListener("change",()=>{
 if(!state||stopped)return
 if(comparing())return render()
 const active=activePane()?.id
 standardLayout()
 if(active)navigate(active)
 else render()
})
load()
setInterval(timers,1000)
setInterval(()=>load(projectID(),true,true),1500)
