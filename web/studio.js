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
 stop:"M5 5h14v14H5z",pause:"M7 5v14M17 5v14",play:"M6 4v16l13-8z",refresh:"M20 9a8 8 0 1 0 0 6m0-12v6h-6",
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
const stageText={chat:"可发言",writing:"PI 拟稿中",draft:"任务书待锁定",discuss:"讨论中",review:"方案待审核",revise:"需要修订",done:"已结束"}
const shortName=model=>(model||"未选择").replace(/^ext:[a-f0-9]+:/,"").replace(/^claude-opus$/,"Opus").replace(/^claude-sonnet$/,"Sonnet").replace(/^claude-/,"").replace(/^gemini-/,"Gemini ").replace(/^gpt-/,"GPT-")
 .replace(/^(opus|sonnet|haiku|fable)-(\d+)(?:-(\d+))?$/i,(_,c,a,b)=>c[0].toUpperCase()+c.slice(1)+" "+a+(b?"."+b:"")).replace(/-([a-z])([a-z]+)$/i,(_,c,rest)=>" "+c.toUpperCase()+rest).replace("helium","Helium")
const level=v=>({default:"默认",none:"None",minimal:"Minimal",low:"Low",medium:"Medium",high:"High",xhigh:"XHigh",max:"Max"})[v]||v
const seat=(id,...tabs)=>({id,tabs:[id,...tabs]})
const narrow=matchMedia("(max-width:800px)")
const compact=matchMedia("(max-width:1080px)")
const dialog=$("dialog")
let state=null,p=null,layout=[],focus=0,nav="projects",search=""
let busy=false,offline=false,stopped=false,key="",polling=false,composing=false,historyIds=[""],cursor=0,epoch=0
let drafts={topic:"",scope:""},notes=new Map(),positions=new Map(),savedLayouts=new Map(),solo=null
let sideHidden=compact.matches,toastTimer,dialogVersion,drag=null

let setup=null,editGroup=null,newCard=null,turnOptions={},returnTo="",forwarded=null
let sourceDrafts=[]
const icons=["pi","dev","critic","gemini","check"]
const roleIcons={pi:"pi",dev:"dev",critic:"claude",gemini:"gemini",check:"verify"}
const cardIcon=c=>{
 const icon=c?.icon||"pi",model=c?.model?.replace(/^ext:[a-f0-9]+:/,"")
 if(model&&["critic","gemini"].includes(icon)){
   if(model.startsWith("claude-"))return svg("claude","symbol claude")
   if(model.startsWith("gemini-"))return svg("gemini","symbol gemini")
   return svg("critic","symbol pi")
 }
 return svg(roleIcons[icon]||"pi","symbol "+(icon==="critic"?"claude":icon))
}
const config=()=>p?p.team:state.contacts
const members=()=>Object.keys(config()||{})
const lead=()=>p?.lead||"pi"
const isResearch=()=>!!p&&p.stage!=="chat"
const modeName=q=>state.modes[q?.mode]||"科研自治"
const who=r=>({system:"工作台",me:"你",chat:"群聊",brief:"任务书",review:"方案审核",home:"工作台"})[r]||config()[r]?.name||state.contacts[r]?.name||"原成员"
const symbol=r=>({chat:svg("chat"),brief:svg("doc"),review:svg("review"),home:svg("terminal"),me:svg("me","symbol me"),system:svg("settings")})[r]||cardIcon(config()[r]||state.contacts[r])
const paneTitle=r=>r==="chat"?(isResearch()?"团队讨论":p.kind==="direct"?who(lead()):"群聊"):who(r)
const pins=()=>[...new Set(["critic","gemini",...members().filter(k=>k!==lead()),lead()])].filter(k=>members().includes(k)).slice(0,2)
const comparing=()=>layout.length===2&&layout[0].id===pins()[0]&&layout[1].id===pins()[1]
const pages=()=>!p?["home",...members()]:p.kind==="direct"?["chat"]:["chat",...(isResearch()?["brief","review"]:[]),...members()]
const remote=c=>!!c?.engine&&!["local","external"].includes(c.engine)
const routes={local:"Windows 本机",codex:"Server2 · Codex",agy:"Server2 · Antigravity",claude:"Server2 · Claude Code"}
const serviceName=m=>state.info.external?.labels?.[m?.split(":")[1]]||"自定义服务"
const pathName=c=>c.engine==="external"?"Windows · "+serviceName(c.model):remote(c)?routes[c.engine]:c.model?.startsWith("gpt-")?"Windows · Codex":"Windows · Antigravity"
const online=c=>!!(c&&(c.engine==="external"?state.info.external?.models?.[c.model]:remote(c)?state.info.server2?.[c.engine]?.ready:c.model?.startsWith("gpt-")?state.info.ready:state.info.agy?.ready))
const catalog=engine=>engine==="external"?state.info.external?.models||{}:!engine||engine==="local"?state.info.models:state.info.server2?.[engine]?.models||{}
const status=q=>q.recovered?"只读":q.paused?"已暂停":q.stage==="chat"?(q.jobs||q.queue?.length?"处理中":modeName(q)):stageText[q.stage]
const jobs=r=>p?.queue.filter(j=>j.role===r)||[]
const running=r=>jobs(r).some(j=>j.running)&&!p?.paused
const agentState=r=>running(r)?"live":jobs(r).length?"warn":p?.votes[r]?"good":"muted"
const nameModel=t=>(remote(t)?"S2 · ":"")+shortName(t.model)+" · "+level(t.effort)
function receipt(m){
 const model=m.actual_model,effort=m.actual_effort
 const asked=shortName(m.model)+" · "+level(m.effort)
 if(!model&&!effort)return "请求 "+asked+"（未回报）"
 const shown=[model?shortName(model):"",effort?level(effort):""].filter(Boolean).join(" · ")
 const diff=model&&model!==m.model?.replace(/^ext:[a-f0-9]+:/,"")||effort&&effort!==m.effort
 if(diff)return "回报 "+shown+" ｜ 请求 "+asked
 return "回报 "+shown+(!model?" · 请求 "+shortName(m.model)+"（型号未回报）":!effort?" · 请求 "+level(m.effort)+"（档位未回报）":"")
}
function inventoryDetails(name,x,key){
 const entries=Object.entries(x?.models||{}).filter(([m])=>key!=="codex"||m.startsWith("gpt-"))
 const source=({cli:"CLI 目录",cache:"缓存",offline:"离线"})[x?.source]||"待检测"
 const stamp=x?.checked_at?new Date(x.checked_at*1000).toLocaleTimeString("zh-CN",{hour:"2-digit",minute:"2-digit",hour12:false}):""
 const lines=entries.map(([m,levels])=>'<div class="spread catalogLine"><span title="'+esc(m)+'">'+esc(shortName(m))+'</span><span class="hint">'+esc(levels.map(level).join(" · "))+'</span></div>').join("")
 const detail=[x?.version,source,stamp].filter(Boolean).join(" · ")
 return '<details class="modelInventory service" data-provider="'+esc(name)+'"><summary><b>'+esc(name)+'</b>'+tag(x?.ready?entries.length+" 个选项":"未就绪",x?.ready?"good":"warn")+'<span class="hint mono">'+esc(detail)+'</span></summary>'+(x?.error?'<p>'+esc(x.error)+'</p>':"")+lines+'</details>'
}
const tone=s=>s==="支持"?"good":s==="阻断"?"bad":"warn"
const reviewed=()=>p&&["review","revise","done"].includes(p.stage)
const elapsed=n=>n<60?Math.floor(n)+"s":Math.floor(n/60)+"m "+(Math.floor(n)%60)+"s"
function timers(){
 for(const el of document.querySelectorAll("[data-started]"))el.textContent=elapsed(Math.max(0,Date.now()/1000-Number(el.dataset.started)))
}
const projectID=()=>p?.id||""
// A tab can outlive both the Windows bridge and the server process. Check only
// the local app shell. Never reload a draft or put its contents in the URL.
const uiVersion=document.title.match(/^BeagleAgent (\d+\.\d+(?:\.\d+)?) /)?.[1]
let offeredVersion="",checkingVersion=false
function updateRoomLink(){
 const notice=$("clientUpdate")
 if(!notice)return
 notice.hidden=!offeredVersion
 if(notice.hidden)return
 const id=projectID()
 $("availableVersion").textContent=offeredVersion
 $("updatedRoom").href="/?v="+offeredVersion+(/^[a-f0-9]{16}$/.test(id)?"#chat/"+id:"")
}
async function checkClientVersion(){
 if(checkingVersion||!uiVersion||stopped||document.hidden)return
 checkingVersion=true
 try{
   const res=await fetch("/",{cache:"no-store",credentials:"omit",redirect:"error",signal:AbortSignal.timeout(4000)})
   if(!res.ok)return
   const found=(await res.text()).match(/<title>BeagleAgent (\d+\.\d+(?:\.\d+)?) /)?.[1]
   if(!found)return
   offeredVersion=found===uiVersion?"":found
   updateRoomLink()
 }catch{ /* The regular room poll reports connection problems. */ }
 finally{checkingVersion=false}
}
const activePane=()=>layout[focus]||layout[0]
const version=()=>p?{id:p.id,seq:p.seq,ticket:p.ticket,round:p.round}:{}
const pending=()=>state.projects.filter(q=>!q.recovered&&["draft","review","revise"].includes(q.stage))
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
 const base=p?"chat":"home",tabs=isResearch()?["brief","review"]:[]
 const pair=p?.kind==="direct"?[]:pins()
 layout=narrow.matches?[seat(base,...pair,...tabs)]:[seat(base,...tabs),...pair.map(k=>seat(k))]
 document.documentElement.style.removeProperty("--width")
 document.documentElement.style.removeProperty("--height")
}
function navigate(id,i=focus,force=false){
 if(!pages().includes(id))return
 if(narrow.matches&&comparing()&&!pins().includes(id))standardLayout()
 const found=layout.findIndex(t=>t.id===id)
 if((!force||(!p&&id==="home"))&&!narrow.matches&&found>=0)i=found
 if(narrow.matches)i=comparing()&&found>=0?found:0
 const pane=layout[i]
 if(!pane.tabs.includes(id))pane.tabs.push(id)
 pane.id=id
 focus=i
 if(compact.matches)sideHidden=true
 render()
}
function addPane(id){
 if(!p&&id==="home"&&layout.some(q=>q.id===id))return navigate(id)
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
function docBlock(title,s){
 return `<h3>${esc(title)}</h3><div class="text">${esc(s)}</div>`
}
function brief(){
 const draft=p.stage==="draft"
 return `<div class="document"><div class="spread"><h2>总任务书</h2>${tag(draft?"待锁定":p.stage==="writing"?"拟稿中":p.stage==="done"&&!p.proposal?"未锁定":"已锁定",draft?"warn":"good")}</div>
 ${docBlock("研究问题",p.topic)}${p.scope?docBlock("范围与约束",p.scope):""}
 ${docBlock(draft?"PI 草案":"任务书内容",p.brief||"正在拟定…")}
 ${draft&&!p.recovered?`<div class="cluster">${btn("edit","编辑并锁定","lock","primary")}${btn("end","结束讨论","","quiet")}</div>`:""}</div>`
}
function review(){
 if(!p.proposal)return `<div class="document"><h2>方案审核</h2><p class="muted">${esc(p.decision||"等 PI 汇总出唯一方案后，可在这里查看完整表决与分歧。")}</p>${btn("open:chat","查看讨论","chat","secondary")}</div>`
 const voters=members().filter(r=>r!==lead()),votes=Object.values(p.votes)
 const voteRows=voters.map(r=>{
   const v=p.votes[r]
   return `<div class="vote"><div class="author">${symbol(r)}<b>${esc(who(r))}</b>${tag(v?v.stance:"等待表决",v?tone(v.stance):"muted")}</div>${v?`<div class="text">${esc(v.text)}</div>`:""}</div>`
 }).join("")
 const locked=p.paused||p.queue.length>0||busy
 return `<div class="document"><div class="spread"><h2>待审方案 · R${esc(String(p.round).padStart(2,"0"))}</h2>${tag(status(p))}</div>
  <div class="text">${esc(p.proposal)}</div>
  <h3>独立表决　${votes.length} / ${voters.length}</h3>${voteRows}
  ${p.decision?docBlock("你的决定",p.decision):""}
  ${p.stage==="revise"?'<p class="warn">存在阻断或多份保留意见，需要修订后重新评审。</p>':""}
  ${!p.recovered&&["review","revise"].includes(p.stage)?`<div class="cluster">
   ${p.stage==="review"?btn("approve","采纳方案","check","primary",disabled(locked)):""}
   ${btn("revise","退回修订","refresh","secondary",disabled(locked))}${btn("end","结束讨论","","quiet",disabled(locked))}
   </div><p class="hint">采纳只记录你的决定。不会启动实验。</p>`:""}
  ${p.history.map(h=>`<details><summary>第 ${esc(h.round)} 轮方案和退回原因</summary>${docBlock("原方案",h.proposal)}${Object.entries(h.votes).map(([r,v])=>docBlock(who(r)+" · "+v.stance,v.text)).join("")}${docBlock("退回原因",h.note)}</details>`).join("")}</div>`
}
function paintPane(i){
 const node=$("abc"[i]),pane=layout[i]
 if(!pane){node.innerHTML="";return}
 const id=pane.id
 const tabs=pane.tabs.map(r=>`<div class="tab ${r===id?"on":""}">
  <button class="tabName" data-do="tab:${i}:${r}" aria-pressed="${r===id}">${symbol(r)}${esc(paneTitle(r))}${running(r)?dot("live"):""}</button>
  ${tool("closeTab:"+i+":"+r,"关闭 "+paneTitle(r),"close")}</div>`).join("")
 const content=!p&&id==="home"?form():id==="brief"?brief():id==="review"?review():transcript(id)
 const foot=!p||id==="brief"||id==="review"?"":composer(id,i)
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
 dialogVersion={...version(),rev:state?.rev,directory_version:state?.directory_version}
 dialog.innerHTML=`<div class="spread modalHead"><h2 id="dialog-title">${esc(title)}</h2>${tool("close","关闭","close")}</div>
  <div class="modalBody">${html}<div id="problem" role="alert"></div></div>`
 if(!dialog.open)dialog.showModal()
 dialog.scrollTop=0
}
function closeModal(){
 clearPairing()
 clearKeyField()
 dialog.close()
 dialog.replaceChildren()
}
function sourceButton(){
 if(!state.local_history||p&&p.storage!=="drive"||!p&&state.standalone&&state.drive.state!=="ready")return ""
 const count=(p?p.sources:sourceDrafts)?.length||0
 return btn("history",count?"项目背景 · "+count:"导入 Codex 聊天","folder","small quiet")
}
function sourceDialog(){
 if(state.demo)return settings()
 const rows=p?.sources||(!p?sourceDrafts:[])
 const canAdd=!p?.recovered&&(!p||(["chat","draft"].includes(p.stage)&&!p.queue.length&&!p.outbox?.length))&&rows.length<12
 popup("项目背景 · 本机 Codex",`
  <div class="grantBox">
   <div class="spread"><strong>${esc(p?.title||"待创建的科研课题")}</strong>${tag(p?"当前会话":"未上传")}</div>
   <div class="hint">${p?"只对当前会话成员可见，后续加入者也能使用。独立盲审只读取盲审材料。":"预览后先加入本机草稿。点「请 PI 拟定任务书」后，才会交给所选成员并归档到 Drive。"}</div>
  </div>
  ${rows.map((s,n)=>`<details class="sourceEntry"><summary>${esc(s.name)} · ${s.text.length.toLocaleString()} 字</summary><pre>${esc(s.text)}</pre>${!p?btn("dropSource:"+n,"移除草稿","","secondary small"):""}</details>`).join("")}
  ${canAdd?`<p>按项目选择一段旧聊天。仅提取用户和 Codex 公开发言，排除工具输出、内部推理和附件。预览期间内容留在 Windows。</p>
   <div id="sourceChooser">${btn("sourceList","选择本机项目","folder","primary")}</div>`:p?.recovered?"":"<p>发言进行中或任务书锁定后不能导入新背景。每个会话最多 12 份。</p>"}
  <div class="hint sourceNote">长对话会按当前问题选取相关及近期片段供 Agent 参考。单个会话合计最多 12 万字。</div>
 `)
}
async function sourceList(){
 const box=$("sourceChooser")
 if(!box)return
 box.textContent="正在读取本机项目列表…"
 try{
   const {items}=await api("/history",{action:"list"})
   if(!box.isConnected)return
   if(!items.length){box.textContent="当前 Windows 账号没有可读取的 Codex 会话。";return}
   const paths=[...new Set(items.map(r=>r.project))]
   box.innerHTML=select("sourceProject","本机项目",'<option value="">请选择项目目录</option>'+options(paths.map((_,i)=>String(i)),null,i=>paths[i]))+
    '<div id="sourceThreads"></div><div id="previewArea"></div>'
   $("sourceProject").onchange=()=>{
     $("previewArea").replaceChildren()
     const project=paths[$("sourceProject").value]
     const list=items.filter(r=>r.project===project)
     $("sourceThreads").innerHTML=project?select("sourceThread","旧聊天",'<option value="">请选择一条聊天</option>'+options(list.map(r=>r.id),null,id=>{const r=list.find(e=>e.id===id);return r.date+" · "+r.title}))+actions(btn("previewSource","预览公开对话","doc","secondary")):""
     if($("sourceThread"))$("sourceThread").onchange=()=>$("previewArea").replaceChildren()
   }
 }catch(error){box.textContent=error.message}
}
async function previewSource(){
 const id=$("sourceThread")?.value,area=$("previewArea")
 if(!id)return fail("请先选择一条聊天。")
 const name=$("sourceThread").selectedOptions[0].textContent
 area.textContent="正在本机提取对话…"
 try{
   const sample=await api("/history",{action:"preview",id})
   if(!area.isConnected||$("sourceThread")?.value!==id)return
   area.innerHTML=`<div class="hint sourceNote">${sample.truncated?"记录较长，仅保留最近 12 万字。":""}可直接编辑。请移除凭据和不相关资料，自动遮挡可能有遗漏。</div>`+
      input("sourceTitle","背景标题",name,160)+field("sourceText","将要导入的内容",10,120000,sample.text)+
      '<div id="sourceCount" class="hint"></div>'+
      `<p>${p?"确认后上传至本会话的 Drive 归档，后续参与讨论的 Agent 可以使用。":"本次只放入科研草稿，创建课题时才上传。"}</p>`+
      actions(cancel(),btn("importSource",p?"确认导入并同步 Drive":"加入新课题草稿","check","primary"))
   const refresh=()=>{$("sourceCount").textContent=valueOf("sourceText").length.toLocaleString()+" 字 · 仅预览，未上传"}
   $("sourceText").oninput=refresh;refresh();area.scrollIntoView({block:"nearest"})
 }catch(error){area.textContent=error.message}
}
async function importSource(){
 const name=valueOf("sourceTitle"),text=valueOf("sourceText")
 if(!name||!text)return fail("请填写标题和内容。")
 const prev=p?.sources||(!p?sourceDrafts:[])
 if(prev.reduce((n,row)=>n+row.text.length,text.length)>120000)return fail("项目背景总计不能超过 12 万字。")
 if(prev.some(row=>row.text===text))return fail("这段对话已导入。")
 if(p){
   if(p.id!==dialogVersion.id||p.storage!=="drive")return fail("会话已切换，请重新确认。")
   if(await act("attach_history",{sources:[{name,text}]},true))toast("已加入项目背景，归档状态见底栏。")
 }else{
   sourceDrafts.push({name,text})
   closeModal();render();toast("已加入课题草稿，创建后才会同步。")
 }
}
const actions=(...items)=>'<div class="cluster actions">'+items.join("")+'</div>'
const field=(id,label,n,max,text="")=>`<label class="field">${esc(label)}<textarea autocomplete="off" spellcheck="false" id="${id}" rows="${n}" maxlength="${max}">${esc(text)}</textarea></label>`
const cancel=()=>btn("close","取消","","quiet")
function choosePane(i,split=false){
 const list=pages()
 popup(split?"拆分面板":"打开标签页",list.map(r=>`<button class="navItem" data-do="${split?"addPane":"tab"}:${i}:${r}">${symbol(r)}${esc(paneTitle(r))}<span class="grow"></span><span class="muted">${config()[r]?esc(nameModel(config()[r])):""}</span></button>`).join(""))
}
function archiveLabel(){
 if(state.standalone){
   if(p?.recovered)return "已恢复 · 只读"
   if(p?.storage==="drive")return state.drive.verified?.[p.id]===p.seq?"Drive 已校验":state.drive.problem?"待重试 · 请勿退出":"正在备份 · 请勿退出"
   if(!p&&state.drive.pending)return "待备份 "+state.drive.pending+" 项"
   return !p&&state.drive.state==="ready"?"本机 · 已连接 Drive":"仅内存 · 退出清空"
 }
 const a=state.archive
 if(!a||a.state==="memory")return "仅内存"
 if(a.state==="ready"){
   if(a.pending)return "正在保存 · "+a.pending
   if(state.drive?.transport==="rclone"&&p?.storage==="drive"){
     if(state.drive.problem)return "Server2 已保存 · 备份待重试"
     if(state.drive.pending)return "Server2 已保存 · 待备份 "+state.drive.pending
     if(state.drive.state!=="ready")return "Server2 已保存 · 等待连接"
     return state.drive.revision?"Drive 已校验":"等待首次备份"
   }
   return p?.storage==="drive"?"Drive 已同步":!p&&state.drive?.state==="ready"?"Drive 已连接":"Server2 已同步"
 }
 return {connecting:"正在连接归档",offline:"归档已断开",drive_error:"Drive 等待同步",disk_error:"Server2 暂存失败",conflict:"归档版本冲突",large:"会话过大"}[a.state]||"未同步"
}
function driveLabel(){
 const d=state.drive
 if(d?.problem)return "Drive 需处理"
 if(d?.node==="Server2"&&d.state==="off")return "Server2 待授权"
 return {off:"连接 Drive",locked:"重连 Drive",authorizing:"Drive 授权中",ready:"Drive 已连接",error:"重连 Drive"}[d?.state]||"Google Drive"
}
function localDriveDialog(d){
 const ready=d.state==="ready",waiting=d.state==="authorizing"
 const summary=waiting?(d.challenge||"正在等待 Google 确认或读取备份…"):ready?
    "已读取 "+d.recovered+" 个历史会话 · 待校验 "+d.pending+" 个新会话":"本机可独立运行。仅在连接后新建的会话会自动备份，包含单聊。"
 const controls=waiting?'<p>只在 Google 官方页面输入此设备码，验证后会自动刷新。请勿分享。</p>':
   ready?'<p>备份保存到 BeagleAgent / Device_Sessions。Server2 的归档只读。本次登录只在内存中有效。</p>'+
    '<a target="_blank" rel="noopener noreferrer" href="https://drive.google.com/drive/folders/'+encodeURIComponent(d.folder)+'">打开 Drive 中的 BeagleAgent ↗</a>'+
    (d.pending?actions(btn("retryDevice","立即重试","refresh","secondary")):""):
   '<p>用原账号和原应用授权，仅申请 drive.file。凭据只在内存中使用。没有旧客户端时可用下方离线恢复。</p>'+
   '<label class="field">Google OAuth 客户端文件（可选）<input type="file" id="driveFile" accept=".json,application/json" autocomplete="off"></label>'+
   select("deviceMethod","授权方式",options(["device","desktop"],"device",v=>v==="device"?"电视和输入功能受限的设备 · 手机确认":"桌面应用 · 浏览器确认"))+
   '<details><summary>没有 JSON，手动输入客户端信息</summary>'+input("deviceID","Client ID","",220)+
   '<label class="field">Client secret<input type="password" id="deviceSecret" maxlength="160" autocomplete="new-password" spellcheck="false"></label></details>'+
   '<label class="providerConsent"><input type="checkbox" id="deviceCreate">首次使用且没有备份时，允许创建独立空间。换机恢复请留空。</label>'+
   actions(btn("deviceLogin","连接并读取云端记忆","lock","primary"))
 const offline=waiting?"":'<details class="restoreBox"><summary>从已下载的备份目录恢复</summary>'+
    input("backupPath","本机 BeagleAgent 根目录","",520,"包含 Workspace 或 Device_Sessions 的目录")+
    '<p>只读校验，在内存中打开。不上传，不自动运行历史任务。</p>'+actions(btn("openBackup","校验并打开","folder","secondary"))+'</details>'
 popup("本机工作台 · 记忆与备份",'<div class="grantBox" '+(waiting||ready?'id="driveStatus"':'')+'><div class="spread"><strong>Google Drive</strong>'+tag(driveLabel(),ready&&!d.problem?"good":"warn")+'</div>'+
   '<div role="status" class="hint">'+esc(summary)+'</div>'+(d.problem?'<p class="warn">'+esc(d.problem)+'</p>':"")+
   '</div>'+controls+offline)
}
async function deviceAction(cmd){
 if(!state.standalone)return
 let data={action:"retry"}
 if(cmd==="openBackup")data={action:"restore",path:valueOf("backupPath")}
 if(cmd==="deviceLogin"){
   const file=$("driveFile").files[0]
   let client={client_id:valueOf("deviceID"),client_secret:valueOf("deviceSecret")}
   if(file){
     if(file.size>16384)return fail("请选择 Google OAuth 客户端 JSON。")
     try{client=JSON.parse(await file.text()).installed}catch{return fail("无法读取客户端文件。")}
   }
   if(!client?.client_id||!client.client_secret)return fail("请选择客户端 JSON 或输入对应的 ID 和密钥。")
   data={action:"connect",scope:"new",method:valueOf("deviceMethod"),create:$("deviceCreate").checked,
         client_id:client.client_id,client_secret:client.client_secret}
   $("deviceSecret").value=""
 }
 busy=true;epoch++
 try{
   state.drive=await api("/drive",data)
   if(cmd==="openBackup"){
     closeModal();nav="projects";search=""
     busy=false;await load("")
     toast("已校验。可在左侧会话列表查看只读记录。")
   }else{render();driveDialog()}
 }catch(error){fail(error.message)}
 finally{busy=false}
}
function localContinue(){
 if(!p?.recovered)return
 const cloud=state.drive.state==="ready"
 const notice=cloud?"新会话和其中的历史、背景将备份到当前 Google Drive。":"新会话仅保存在本机内存中，退出后丢失。需要跨设备使用时，请先连接 Drive。"
 popup("在本机续聊",'<p>保留原会话和成员职责，另建'+(p.kind==="direct"?"单聊":"讨论组")+'。请为离线成员重新选择本机模型。不会恢复队列、发起讨论或自动批准实验。</p><div class="grantBox">'+esc(notice)+'</div>'+
   actions(cancel(),btn(cloud?"forkCloud":"forkMemory","确认新建续聊","chat","primary")))
}
function driveDialog(){
 if(state.demo)return settings()
 const d=state.drive
 if(!d)return
 if(state.standalone)return localDriveDialog(d)
 const ready=d.state==="ready"&&!d.problem,waiting=d.state==="authorizing"
 const link=ready&&d.folder?`<a href="https://drive.google.com/drive/folders/${encodeURIComponent(d.folder)}" target="_blank" rel="noopener noreferrer">打开日志目录 ↗</a>`:""
 const status=ready?(d.pending?"正在保存 "+d.pending+" 项":"已连接 · "+d.count+" 个云端会话"):driveLabel()
 if(d.node==="Server2"){
   const portable=d.transport==="rclone"
   const notice=waiting?"Server2 正在验证授权，请稍候。":ready?"关闭 Windows 后，Server2 仍会运行服务器任务并自动备份。":"请在 Server2 的 SSH 终端运行下方命令，按终端提示完成授权。"
   return popup("Server2 · Google Drive",`<div id="driveStatus" class="grantBox">
    <div class="spread"><strong>服务器归档</strong>${tag(status,ready&&!d.pending?"good":"warn")}</div>
    <div class="hint" role="status">${esc(d.problem||notice)}</div>
    </div>
    ${ready?`<div class="spread grantLinks"><b>BeagleAgent / ${esc(d.epoch||"logs")}</b>${link}</div>`:waiting?"":`<pre>${d.saved_client||d.count?"Beagle --drive":"Beagle --drive-init"}</pre><p>在手机打开终端显示的 Google 地址，输入短码。Windows 不接收密钥。</p>`}
    ${portable?`<div class="service spread"><b>最后校验</b><span>${d.committed?esc(new Date(d.committed*1000).toLocaleString()):"暂无已校验版本"}</span></div>`:""}
    ${p?`<div class="service spread"><b>当前会话</b>${tag(p.storage==="drive"?"Google Drive · "+p.id:"Server2 · 保持原位置")}</div>`:""}
    <p>仅归档新建的单聊、群聊和科研课题。旧会话仍只保存在 Server2。Windows 不写聊天日志。</p>
    ${portable&&ready?`<p class="hint">如果 Google 应用仍处于测试状态，授权通常 7 天后到期。届时在 Server2 运行 <code>Beagle --drive</code>，用手机重新确认即可。</p>`:""}`+
    actions(btn("close","关闭","","secondary")))
 }
 const info=d.problem||(waiting?"请在 Google 授权页选择个人账号。授权完成后，工作台会自动刷新。":
    d.state==="locked"?"有 "+d.count+" 个会话等待恢复。请使用原 Google 账号重新授权。":
    !d.available?"请先连接 Server2 索引服务。":
    ready?"新建单聊、群聊和科研课题将直接保存到此目录。":"选择个人 Google 账号后，工作台会自动创建下方目录。")
 const remote=d.node==="Server2"
 popup(remote?"Server2 → Google Drive":"Google Drive · 会话日志",`<div class="grantBox" id="driveStatus">
 <div class="spread"><strong>仅保存今后新建的会话</strong>${tag(status,ready?"good":"warn")}</div>
 <div class="hint" role="status">${esc(info)}</div></div>
 <div class="spread grantLinks"><b>我的云端硬盘 / BeagleAgent / logs</b>${link}</div>
 ${p?`<div class="service spread"><b>当前会话</b>${tag(p.storage==="drive"?"Google Drive · "+p.id:state.archive?.state==="memory"?"仅内存":"Server2 · 保持原位置")}</div>`:""}
 <p>启用后的新会话包含单聊、群聊和科研审批。已有会话继续在 Server2 更新，不会补传。云端 JSON 保留最近两次快照，Server2 保留索引、通讯录和用量。</p>
 ${!ready&&!waiting&&d.available?`<label class="field">BeagleAgent 桌面应用 OAuth 配置
 <input id="driveFile" type="file" accept=".json,application/json" autocomplete="off"></label>
 <div class="hint">${d.saved_client?"可留空，继续使用已保存的桌面应用。":"请选择 Google Cloud 下载的 client_secret…json。"}请勿选择服务账号或 OpenAI 密钥。</div>
 <div class="grantLinks"><a href="https://console.cloud.google.com/auth/clients" target="_blank" rel="noopener noreferrer">Google Cloud 客户端 ↗</a>
 <a href="https://console.cloud.google.com/apis/library/drive.googleapis.com" target="_blank" rel="noopener noreferrer">启用 Drive API ↗</a></div>`:""}
 <p>仅请求 drive.file 权限。请保持目录私有。Windows 不写聊天日志。${remote?"Server2 在个人目录保存续期凭据，暂存待同步记录，云端回读验证后清掉暂存。测试版授权可能在 7 天后需续签。":"重启工作台后需重新授权。"}</p>`+
 actions(btn("close",ready||waiting?"关闭":"取消","","quiet"),
   ready||waiting?"":btn("connectDrive",d.state==="off"?"连接 Google Drive":"重新授权","folder","primary",disabled(!d.available))))
}
async function connectDrive(){
 if(state.resident||state.drive?.node==="Server2")return driveDialog()
 const file=$("driveFile")?.files[0]
 if((!file&&!state.drive.saved_client)||file?.size>16384)return fail("请选择 Google Cloud 的桌面应用 OAuth JSON 文件。")
 busy=true;epoch++
 try{
   const params={action:"connect",scope:"new"}
   if(file){
     let desktop
     try{desktop=JSON.parse(await file.text()).installed}catch{}
     if(!desktop?.client_id||!desktop.client_secret||desktop.project_id!=="beagleagent"&&state.resident)return fail("请选择 BeagleAgent 项目下载的 Desktop app 类型 OAuth JSON。")
     Object.assign(params,{client_id:desktop.client_id,client_secret:desktop.client_secret})
   }
   state.drive=await api("/drive",params)
   render();driveDialog()
 }catch(e){fail(e.message)}
 finally{busy=false}
}
function grantDialog(){
 if(state.demo)return settings()
 const g=state.credits
 if(!g)return settings()
 const used=Math.min(100,g.amount?100*(g.estimated+g.reserved)/g.amount:0)
 const links='<a href="https://platform.openai.com/settings/organization/billing/credit-grants" target="_blank" rel="noopener noreferrer">核对赠额 ↗</a> <a href="https://platform.openai.com/api-keys" target="_blank" rel="noopener noreferrer">创建项目密钥 ↗</a>'
 popup("OpenAI API 额度",`<div class="grantBox">
   <div class="spread"><strong>${g.active?"赠额优先":"当前使用订阅"}</strong>${tag(g.active?(g.calls?"已成功调用 API":"待首次调用验证"):g.reason,g.active&&g.calls?"good":"muted")}</div>
   ${g.configured?`<div class="grantValue">$ ${g.estimated.toFixed(4)} <small>估算已用 / $${g.amount.toFixed(2)}</small></div>
   <div class="grantMeter"><i style="width:${used}%"></i></div>
   <div class="spread hint"><span>已用 ${g.calls} 次 · 预留 $${g.reserved.toFixed(4)}</span><span>${esc(g.until)} 停用</span></div>`:""}
   <div class="hint">适用模型　${g.models.map(esc).join("、")}。其他模型沿用订阅。余额不足或到期时切回订阅。</div>
 </div>
 <div class="spread grantLinks"><b>${g.configured?"更新本期额度":"配置本期额度"}</b><span>${links}</span></div>
 <label class="field">项目 API Key<input id="grantKey" type="password" placeholder="粘贴完整密钥，仅保存在本次 Windows 进程内存" aria-describedby="grantKeyHint grantKeyError" autocomplete="new-password" spellcheck="false" autocapitalize="off"></label>
 <div id="grantKeyHint" class="hint">从创建密钥弹窗或密码管理器复制完整 Secret Key。请勿填写列表缩略值、Tracking ID 或名称。</div>
 <div id="grantKeyError" role="alert"></div>
 <div class="keyCheck">${btn("checkKey","校验密钥","check","secondary small")}<span class="hint" id="keyResult" role="status">${g.configured?"留空可校验已启用的密钥。":""}只向 OpenAI 查询模型列表，不生成内容，不启用额度。</span></div>
 <div class="cols">
 <label class="field">当前剩余赠额（美元）<input id="grantAmount" type="number" min="0.01" max="200" step=".01" placeholder="按实际余额填写，最多 200" autocomplete="off"></label>
 <label class="field">赠额到期日（非密钥到期日）<input id="grantUntil" type="date" autocomplete="off"></label>
 </div>
 <label class="grantConfirm"><input type="checkbox" id="grantOnly" autocomplete="off"><span>我已核对该密钥所属组织只有赠送额度，没有已购余额、付费结算或自动充值，并关闭了订阅额外付费。</span></label>
 <div class="hint grantWarning">平台会在赠额用尽后使用已购余额。工作台无法查看组织账单，估算也无法保证零扣费。不确定时请保持订阅模式。请在每次续期或重启后重新核对。</div>
 ${actions(g.configured?btn("clearGrant","移除密钥","close","quiet"):"",cancel(),btn("saveGrant","启用赠额优先","lock","primary"))}`)
}
function clearKeyField(){
 if($("providerKey"))$("providerKey").value=""
 if($("deviceSecret"))$("deviceSecret").value=""
 for(const id of ["mailSecret","wxSecret"])if($(id))$(id).value=""
 const input=$("grantKey")
 if(input)input.value=""
}
function keyIssue(message){
 const input=$("grantKey")
 if(!input)return fail(message)
 input.setAttribute("aria-invalid","true")
 $("grantKeyError").textContent=message
 input.focus()
 input.select()
}
async function checkKey(){
 const input=$("grantKey"),result=$("keyResult")
 if(!input.value.trim()&&!state.credits.configured)return keyIssue("请粘贴创建时的完整密钥。")
 input.readOnly=true;busy=true;epoch++
 $("grantKeyError").textContent=""
 input.removeAttribute("aria-invalid")
 result.textContent="正在向 OpenAI 查询可见模型…"
 try{
   const info=await api("/grant/check",{secret:input.value.trim()})
   if(input!==$("grantKey"))return
   result.className="hint keyOK"
   result.textContent="OpenAI 已接受模型列表查询。"+(info.models.length?"可见型号为 "+info.models.join("、")+"。":"未列出工作台支持的型号。")+"未核验赠额和生成权限。"+(input.value.trim()?"核对下方信息后仍需点击启用。":"")
 }catch(e){
   if(input!==$("grantKey"))return
   result.className="hint"
   result.textContent="未更改额度设置。"
   keyIssue(e.message)
 }finally{input.readOnly=false;busy=false}
}
async function configureGrant(clear){
 const input=$("grantKey")
 $("problem").textContent=""
 if(!clear&&!input.value.trim())return keyIssue("请先粘贴完整的 OpenAI 项目密钥。")
 if(!clear&&!$("grantOnly").checked)return fail("请先核对赠额和付费设置。未启用 API。")
 const params=clear?{clear:true}:{secret:input.value.trim(),amount:$("grantAmount").value,until:$("grantUntil").value,grant_only:$("grantOnly").checked}
 input.readOnly=true
 busy=true;epoch++
 try{
   state.credits=await api("/grant",params)
   closeModal();render()
   toast(clear?"密钥已移除，恢复订阅":"已配置赠额优先，首次发言时验证密钥")
 }catch(e){
   if(e.field==="grantKey")keyIssue(e.message)
   else fail(e.message)
 }finally{input.readOnly=false;delete params.secret;busy=false}
}
dialog.addEventListener("cancel",clearKeyField)
window.addEventListener("pagehide",clearKeyField)
dialog.addEventListener("input",e=>{
 if(e.target.id==="grantKey"){
   e.target.removeAttribute("aria-invalid")
   $("grantKeyError").textContent=""
   $("keyResult").className="hint"
   $("keyResult").textContent="仅查询模型列表，不生成内容，不启用额度。"
 }
})
function notificationSettings(){
 const n=state.notifications
 if(!n)return ""
 const summary=n.enabled?n.channels.map(k=>k==="mail"?"邮件":"微信").join(" + ")+" · "+n.pending+" 项待审":"邮件 / 微信 · 默认关闭"
 return '<div class="service spread"><div><b>手机提醒与审核</b><div class="hint">'+esc(n.problem||summary)+'</div></div>'+
    btn("notices",n.enabled?"查看提醒":"设置提醒","review","secondary")+'</div>'
}
function noticesDialog(){
 const n=state.notifications
 if(!n)return
 const online=state.drive?.state==="ready"
 const title=state.standalone?"本机":"Server2"
 const line='<div class="grantBox"><div class="spread"><strong>'+title+' · 仅科研待审</strong>'+tag(n.enabled?"已启用":"未启用",n.enabled?"good":"muted")+'</div>'+
   '<div class="hint">仅启用后新建的科研课题。任务书或最终方案需要你处理时发送一次，不发送单聊、普通群聊或过程消息。</div></div>'
 if(n.enabled){
   const rows=Object.entries(n.links).map(([id,url])=>'<div class="service spread"><span class="cut">'+esc(state.projects.find(q=>q.id===id)?.title||"审核表")+'</span><a target="_blank" rel="noopener noreferrer" href="'+esc(url)+'">打开审核表 ↗</a></div>').join("")
   return popup("手机提醒与审核",line+'<p>'+esc(n.channels.map(k=>k==="mail"?"邮件":"微信").join(" + "))+' · 待审 '+n.pending+' · 手机已处理 '+n.processed+'</p>'+
     (n.problem?'<p class="warn">'+esc(n.problem)+'</p>':"")+rows+'<p>使用原 Google 账号打开私人表格。退回时先填 B3，最后在 B4 输入一条完整指令。有效期 48 小时，版本变化后原表失效。关闭后停止检查已有表格。</p>'+
     actions(cancel(),btn("disableNotices","关闭并清空通知凭据","power","danger")))
 }
 if(!online)return popup("手机提醒与审核",line+'<p>先连接私人 Drive，审核表将保存在私有目录中。无需向公网开放工作台。</p>'+actions(cancel(),btn("drive","连接 Drive","folder","primary")))
 popup("手机提醒与审核",line+
   '<label class="providerConsent"><input type="checkbox" id="mailChoice">邮箱提醒 · 通用 SMTP</label>'+
   '<div id="mailConfig" hidden><div class="cols">'+input("mailHost","SMTP 服务器","",253,"例如 smtp.qq.com")+select("mailPort","加密端口",options(["465","587"],"465",v=>v==="465"?"465 · TLS":"587 · STARTTLS"))+'</div>'+
   input("mailSender","发信邮箱（同时用作用户名）","",240,"请输入完整邮箱地址")+
   '<label class="field">SMTP 授权码 / 应用专用密码<input id="mailSecret" type="password" maxlength="256" autocomplete="new-password" spellcheck="false"></label>'+
   input("mailTo","接收提醒的邮箱","",240,"可以使用其他邮箱")+'</div>'+
   '<label class="providerConsent"><input type="checkbox" id="wxChoice">微信提醒 · Server 酱 Turbo 服务号</label>'+
   '<div id="wxConfig" hidden><label class="field">SendKey<input id="wxSecret" type="password" placeholder="SCT…" maxlength="163" autocomplete="new-password" spellcheck="false"></label>'+
   '<p class="hint">微信提醒经第三方 Server 酱转发。请先绑定微信服务号并核对免费额度。<a href="https://sct.ftqq.com/docs/channels/service-account/" target="_blank" rel="noopener noreferrer">配置说明 ↗</a></p></div>'+
   '<p>通知仅含待审类型和私人审核链接。用原 Google 账号在手机 Google 表格中查看、锁定、采纳、退回或结束。锁定和退回会继续讨论，采纳不会执行实验。</p>'+
   '<p class="hint">凭据仅留在'+title+'进程内存中，重启后需重新配置。'+(state.standalone?"请保持本机工作台运行。":"通过已配对的 SSH 连接发至 Server2，Windows 离线后仍可提醒。")+'</p>'+
   '<label class="providerConsent"><input type="checkbox" id="notifyConfirm">我确认通知渠道、收件人及费用，允许将待审内容和分歧写入私人 Drive，按我在审核表中的指令处理。</label>'+
   actions(cancel(),btn("enableNotices","启用提醒","check","primary")))
 $("mailChoice").onchange=()=>{$("mailConfig").hidden=!$("mailChoice").checked}
 $("wxChoice").onchange=()=>{$("wxConfig").hidden=!$("wxChoice").checked}
}
async function setNotices(enable){
 const data={action:enable?"enable":"disable"}
 if(enable){
   if(!$("notifyConfirm").checked)return fail("请先核对渠道和权限。")
   data.confirmed=true
   if($("mailChoice").checked)data.mail={host:valueOf("mailHost"),port:Number(valueOf("mailPort")),sender:valueOf("mailSender"),secret:valueOf("mailSecret"),recipient:valueOf("mailTo")}
   if($("wxChoice").checked)data.wechat=valueOf("wxSecret")
   if(!data.mail&&!data.wechat)return fail("请选择邮箱或微信。")
   $("mailSecret").value="";$("wxSecret").value=""
 }
 busy=true;epoch++
 try{
   state.notifications=await api("/notify",data)
   closeModal();render()
   toast(enable?"提醒已启用，等待新课题进入待审阶段。":"已关闭提醒，清除通知凭据。")
 }catch(error){fail(error.message)}
 finally{busy=false}
}
function settings(){
 if(state.demo)return popup("离线演示",'<p>当前展示一个固定的预测误差案例。发送一条普通消息，即可看到三位成员依次完成独立发言、回应与汇总。</p><p>成员、额度和回复均为模拟数据。这里不连接模型、服务器或云盘。退出后会清空本次演示。</p><p>要使用自己的模型，请退出演示并在启动器中选择「本机工作台」，或按使用说明从源码运行。</p>'+actions(cancel(),btn("shutdown","退出工作台","power","quiet")))
 const engines=Object.entries(state.info.server2||{})
 const head=state.credits?`<div class="service spread"><div><b>OpenAI API 额度</b><div class="hint">${state.credits.active?"优先使用赠额 · 不足时回到订阅":esc(state.credits.reason)+" · 使用订阅"}</div></div>${btn("grant",state.credits.configured?"管理额度":"填写 API Key","lock","secondary")}</div>
 ${state.drive?`<div class="service spread"><div><b>Google Drive</b><div class="hint">新建会话 · 含单聊、群聊和科研课题</div></div>${btn("drive",state.drive.state==="ready"&&!state.drive.problem?"查看目录":driveLabel(),"folder","secondary")}</div>`:""}
 <div class="service spread"><div><b>日志与会话</b><div class="hint">${state.standalone?"本机内存运行，仅已校验的云端记录可跨设备读取":state.archive.state==="memory"?"仅当前进程，退出后不保留":p?.storage==="drive"?"Server2 已保存 · Google Drive 自动备份":"Server2 · ~/.local/share/beagleagent/workspace.sqlite3"}</div></div>${tag(archiveLabel(),state.archive.state==="ready"&&!state.archive.pending&&!state.drive?.pending&&!state.drive?.problem?"good":"warn")}</div>`:""
 const waitConfirmed=state.standalone||state.max_turn_seconds===null
 const waitInfo=waitConfirmed?"工作台不限制单次思考时间，仍可随时停止或打断。模型服务自身的限制仍适用。":"当前服务器未确认无限时设置。请检查服务器端版本，更新后重启空闲服务。"
 const expanded=new Set([...dialog.querySelectorAll(".modelInventory[open]")].map(el=>el.dataset.provider))
 const scroll=dialog.scrollTop
 const waitRow='<div class="service spread"><div><b>等待模型回复</b><div class="hint">'+waitInfo+'</div></div>'+tag(waitConfirmed?"不限时":"待确认",waitConfirmed?"good":"warn")+'</div>'
 popup("连接与设置",head+waitRow+phoneSettings()+notificationSettings()+'<div class="service spread"><div><b>自定义模型服务</b><div class="hint">Kimi、DeepSeek 或兼容接口 · '+(state.info.external?.ready?"已连接 "+Object.keys(state.info.external.labels).length+" 项":"默认关闭")+'</div></div>'+btn("providers","管理连接","plus","secondary")+'</div><section id="modelInventory"><h3>Windows 本机</h3>'+inventoryDetails("Codex CLI · ChatGPT",state.info,"codex")+inventoryDetails("Antigravity CLI · Google",state.info.agy,"agy")+
 (engines.length?'<h3>Server2 · SSH</h3>'+engines.map(([k,v])=>inventoryDetails(routes[k],v,k)).join("")+
 '<p>Server2 的 Claude 使用 Claude Code 订阅，Antigravity 只提供 Gemini。模型别名会随服务商变化。</p>':"")+
 '<p>展开查看模型和推理档位。启动时及每 15 分钟刷新目录，已有会话保留原选择。发言下方的“回报”来自 CLI 或 API，缺少回报时仅显示请求值。</p></section>'+
 `
 <p>Windows 不写本地聊天日志。关闭网页不会退出工作台。${state.standalone?"换设备可用原应用重新连接 Drive，或打开已下载的备份。":"Server2 输入 Beagle 可再次打开页面。"}</p>`+
 actions(btn("check","重新检测","refresh","secondary"),btn("shutdown","退出工作台","power","quiet")))
 for(const el of dialog.querySelectorAll(".modelInventory"))el.open=expanded.has(el.dataset.provider)
 dialog.scrollTop=scroll
}
function confirmAction(action){
 if(action==="edit"){
   popup("审核并锁定任务书",field("draft","确认目标、范围、基线、停止条件，补全待确认项",13,6000,notes.get(p.id+"draft")??p.brief)+
   `<p>锁定后按额度设置调用选定成员，评审材料交给对应模型服务商。${Object.keys(p.pool||{}).length?"PI 可从候选专家中额外邀请成员。":""}本轮预计 ${2*members().length-1} 次基础调用，锁定后不能改动研究范围。</p>`+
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
   popup("退出工作台",`<p>${state.resident?"仅断开 Windows 并移除本机内存密钥。Server2 将继续独立调度和归档。本机正在发言时退出，相关任务会暂停等待确认。":"停止所有调用并移除内存中的密钥。尚未归档的会话将在退出时清空。"}离线示例将清空。</p>`+actions(cancel(),btn("confirm:shutdown","退出工作台","power","danger")))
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
 if(!res.ok)throw Object.assign(new Error(data.error||"请求未完成。"),{field:data.field})
 return data
}
function receive(data,record=true){
 const old=projectID(),id=data.project?.id||""
 if(old!==id)window.Shots?.hide()
 if(state&&old!==id)savedLayouts.set(old,{layout:copy(layout),focus,solo,narrow:narrow.matches})
 const initial=!state
 const previous=state?.directory_version
 state=data;p=data.project
 if(initial||old!==id)updateRoomLink()
 normalizeWorkspace(data,previous)
 if(initial||old!==id){
   if(record&&historyIds[cursor]!==id){
     historyIds.splice(cursor+1);historyIds.push(id);cursor++
   }
   const saved=savedLayouts.get(id)
   if(saved&&saved.narrow===narrow.matches){layout=saved.layout;focus=saved.focus;solo=saved.solo}
   else standardLayout()
   if(!p&&!members().length)layout=[seat("home")]
   search=""
   if(compact.matches)sideHidden=true
 }
 if(layout.some(t=>t.tabs.some(r=>!pages().includes(r))))standardLayout()
 render()
 if(dialog.open&&$("modelInventory"))settings()
 if((initial&&(!state.resident||state.drive?.transport==="rclone")&&location.hash==="#drive")||(dialog.open&&$("driveStatus")))driveDialog()
 if(initial&&location.hash==="#api")grantDialog()
 if(initial&&location.hash==="#usage")usage()
 if(/^#chat\/[a-f0-9]{16}$/.test(location.hash)){
   const target=location.hash.slice(6)
   history.replaceState(null,"",location.pathname+location.search)
   if(p?.id!==target)toast("未找到此会话，请在侧栏选择。")
 }
 if(/^#phone\/[a-f0-9]{16}$/.test(location.hash)){
   const target=location.hash.slice(7)
   history.replaceState(null,"",location.pathname+location.search)
   if(state.mobile_access&&p?.id===target&&["group","research"].includes(p.kind))openPairing()
   else toast("无法配对此会话，请在 Server2 工作台选择群聊或科研课题。")
 }
}
async function load(id=projectID(),record=true,light=false){
 if(stopped||busy||(light&&(polling||drag||composing||(dialog.open&&!$("modelInventory")&&(!$("driveStatus")||$("driveFile")||$("backupPath")?.matches(":focus")))||$("access"))))return
 const token=light?epoch:++epoch
 polling=true
 try{
   const path="/room?id="+encodeURIComponent(id)+(light&&state?"&rev="+encodeURIComponent(state.rev):"")
   const data=await api(path)
   if(token!==epoch||stopped)return
   const wasOffline=offline
   offline=false
   if(!data.unchanged){
     if(!state&&!id&&data.projects.length){
       const requested=location.hash.match(/^#(?:phone|chat)\/([a-f0-9]{16})$/)?.[1]
       if(!requested||data.projects.some(q=>q.id===requested))return await load(requested||data.projects[0].id)
     }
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
   if(action==="open_chat"||action==="local_continue")nav="projects"
   if(action==="open_chat"&&data.project?.mode==="research"){
     drafts={topic:"",scope:""}
     nav="projects"
   }
   if(action==="lock")notes.delete(p.id+"draft")
   if(action==="revise")notes.delete(p.id+"revision")
   if(dialog.open)closeModal()
   offline=false
   busy=false
   receive(data)
   if(action==="configure"){standardLayout();render()}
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
 window.Shots?.reset()
 closeModal()
 p=state=setup=editGroup=forwarded=null;notes.clear();positions.clear();drafts={};savedLayouts.clear();turnOptions={};key=""
 document.body.innerHTML='<main class="bye"><img src="/beagle.svg" alt="" class="logo"><h2>工作台已退出</h2><p>本次会话已结束。重新启动 BeagleAgent 即可创建新课题。</p></main>'
}
function splitOrRestore(i){
 if(solo){layout=solo.layout;focus=solo.focus;solo=null}
 else if(layout.length>1){
   solo={layout,focus:i};layout=[copy(layout[i])];focus=0
 }else standardLayout()
 render()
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
   navigate("home",0,true);$("topic")?.focus()
 }
 if(cmd==="switch"){
   const queue=nav==="queue"
   await load(arg)
   if(p?.id===arg&&queue&&isResearch())navigate(p.stage==="draft"?"brief":"review",0,true)
 }
 if(cmd==="back"||cmd==="forward"){
   const n=cursor+(cmd==="back"?-1:1)
   if(n>=0&&n<historyIds.length){cursor=n;await load(historyIds[n],false)}
 }
 if(cmd==="open")navigate(arg,["chat","brief","review"].includes(arg)?0:focus)
 if(cmd==="layout"){standardLayout();render()}
 if(cmd==="compare"){
   if(comparing()){standardLayout();return render()}
   if(pins().length<2)return toast("需要两位成员。")
   solo=null;layout=pins().map(k=>seat(k));focus=0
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
 if(cmd==="drive")return driveDialog()
 if(cmd==="history")return sourceDialog()
 if(cmd==="sourceList")return sourceList()
 if(cmd==="previewSource")return previewSource()
 if(cmd==="importSource")return importSource()
 if(cmd==="dropSource"&&!p){sourceDrafts.splice(i,1);render();return sourceDialog()}
 if(cmd==="connectDrive")return connectDrive()
 if(cmd==="grant")return grantDialog()
 if(cmd==="checkKey")return checkKey()
 if(cmd==="saveGrant"||cmd==="clearGrant")return configureGrant(cmd==="clearGrant")
 if(cmd==="usage")usage()
 if(cmd==="help")help()
 if(await studioAction(cmd,arg,more,i))return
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
 if(cmd==="send"||cmd==="queue")return submitMessage(i,cmd==="queue")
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
document.addEventListener("keydown",e=>{
 if(stopped||composing||e.isComposing||e.repeat)return
 const el=e.target
 if(dialog.open){
   if(el.id==="access"&&e.key==="Enter")trigger("access")
   return
 }
 if(e.key==="Escape"&&compact.matches&&!sideHidden){sideHidden=true;render();return}
 if(e.key==="Escape"&&el.dataset.note&&p?.queue.length&&!p.paused){
   e.preventDefault();return trigger(isResearch()?"pause":"stop")
 }
 if(e.key==="Enter"&&(e.ctrlKey||e.metaKey)){
   if(el.dataset.note||el.id==="scope"||el.id==="topic"){
     e.preventDefault();trigger(el.dataset.note?(e.shiftKey?"queue:":"send:")+el.id.slice(-1):"create")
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
 if(active&&pages().includes(active))navigate(active)
 else render()
})

const modeNotes={
 direct:"只有当前成员收到这段对话。更换成员时可主动交接。",
 auto:"负责人按任务选择一位或多位成员，多人参与时汇总结果。",
 independent:"相同问题发给每位成员，分别返回答案。",
 discussion:"先独立表达，再互相回应，负责人汇总依据和分歧。",
 parallel:"负责人拆分子任务，成员并行处理，最后合并结果。",
 blind:"只发送本轮原文，隔离角色提示和历史。至少两个模型厂商。",
 cross:"负责人先起草，其他厂商的成员核验，再由负责人汇总。",
 research:"由 PI 拟稿，你锁定任务书后才开始方法评审和表决。"
}
const skills={none:"无附加要求",evidence:"证据分级",counter:"反例检查",checks:"复现核对",scope:"边界核查"}
const options=(values,value,label=x=>x)=>values.map(x=>`<option value="${esc(x)}" ${x===value?"selected":""}>${esc(label(x))}</option>`).join("")
const input=(id,label,value="",n=48,placeholder="")=>`<label class="field">${label}<input autocomplete="off" id="${id}" maxlength="${n}" value="${esc(value)}" placeholder="${esc(placeholder)}"></label>`
const select=(id,label,html,attr="")=>`<label class="field">${label}<select id="${id}" ${attr}>${html}</select></label>`
const valueOf=id=>$(id)?.value.trim()||""
const fullName=c=>c?.name||"未选择"
function freshResearch(){
 const server=["s2_pi","s2_codex","s2_claude","s2_agy","s2_check"]
 if(state.resident&&server.every(k=>state.contacts[k]))return {mode:"research",members:server,lead:server[0],builder:server[1],verifier:server[4],pool:[],title:""}
 const all=Object.keys(state.contacts),ids=[...new Set(["pi","dev","critic","gemini","check",...all])].filter(k=>all.includes(k)).slice(0,5)
 const first=ids[0],second=ids[1]
 return {mode:"research",members:ids,lead:first,builder:second,verifier:ids.includes("check")?"check":ids.at(-1),pool:[],title:""}
}
function normalizeWorkspace(data,old){
 if(!setup||state.directory_version!==old){
   if(!setup||!setup.members.length)setup=freshResearch()
   else {
     setup.pool=setup.pool.filter(k=>state.contacts[k])
     setup.members=setup.members.filter(k=>state.contacts[k])
   }
 }
 if(p&&!p.kind){
   p.kind=p.mode="research";p.lead="pi"
   for(const [k,c] of Object.entries(p.team)){
     p.team[k]={...state.contacts[k],name:k==="critic"&&!p.team.gemini?"Maple":state.contacts[k]?.name||k,...c}
   }
 }
}
function privacy(ids,cards){
 const chosen=ids.map(k=>cards[k]).filter(Boolean)
 const providers=new Set(chosen.map(c=>c.engine==="external"?serviceName(c.model):c.engine==="claude"?"Anthropic":c.model.startsWith("gpt-")?"OpenAI":"Google Antigravity"))
 return [...providers].join("、")+(chosen.some(remote)?"（含 Server2 远程成员）":"")
}
function bar(){
 const badge=(name,v)=>`<button data-do="settings" class="provider" title="${name} 登录状态">${dot(v?"good":"warn")}${name}</button>`
 $("bar").innerHTML=`<div class="barSide">
  ${tool("side","切换侧栏","side")}<img class="logo" src="/beagle.svg" alt=""><span class="brand">${state.demo?"离线演示 · 模拟回复":"BeagleAgent"}</span><span class="ver">${esc(state.direct_vision&&window.Shots?(uiVersion||"0.9.3"):state.screenshots&&window.Shots?"0.9.1":state.mobile_access||state.release==="0.9"?"0.9":state.notifications?"0.8.2":state.model_discovery?"0.8.1":state.release||"0.5")}</span>
  <div class="row crumb">${tool("back","上一会话","back",false,disabled(cursor===0))}${tool("forward","下一会话","next",false,disabled(cursor===historyIds.length-1))}
  <span class="divider"></span>${p?modeName(p):"本机工作台"}${svg("next")}<span class="cut">${esc(p?.title||"新会话")}</span></div></div>
  <div class="barSide">${badge("Codex",state.info.ready)}${badge("Antigravity",state.info.agy?.ready)}
  ${Object.keys(state.info.server2||{}).length?badge("Server2 "+Object.values(state.info.server2).filter(x=>x.ready).length+"/3",Object.values(state.info.server2).every(x=>x.ready)):""}
  <span class="divider"></span>${tool("directory","打开通讯录","team")}${btn("plus","新建","plus","primary")}</div>`
 const compare=comparing()
 $("rail").innerHTML=tool("layout","恢复默认布局","stack",layout.length===3)+
 tool("compare",narrow.matches?"上下对照":"并排对照","compare",compare,disabled(pins().length<2))+
 tool("solo",solo?"还原分屏":"专注面板",solo?"minimize":"maximize",!!solo)+
 '<div class="hr"></div>'+tool("directory","Agent 通讯录","team")+tool("group","发起群聊","chat")+
 tool("open:brief","查看任务书","doc",false,disabled(!isResearch()))+tool("open:review","查看方案和分歧","review",false,disabled(!isResearch()))+
 '<div class="grow"></div>'+tool("usage","工作台累计用量","chart")+tool("settings","设置与登录","settings")+tool("help","帮助","help")
 const total=Object.values(state.usage_by_agent||{}).reduce((n,k)=>n+k.tokens,0)
 $("status").innerHTML=`<div class="row"><button data-do="${p?.storage==="drive"?"drive":"settings"}" title="当前会话的归档状态，Windows 不写本地日志">${dot(state.archive?.state==="ready"&&!state.archive.pending&&!state.drive?.pending&&!state.drive?.problem?"good":"warn")}${esc(archiveLabel())}</button>
 ${state.drive&&(state.standalone||state.archive?.state!=="memory")?btn("drive",state.standalone&&state.drive.state==="off"?"恢复 / 备份":driveLabel(),"folder",state.drive.state==="ready"&&!state.drive.problem?"grantOn":""):""}<span class="statusExtra">· 不写本地日志</span></div>
 <div class="row">${p?`<span class="statusExtra">${status(p)}</span>`:""}
 ${btn("usage",p?p.calls+" 次调用":"用量","chart")}<span class="statusExtra metric">${(p?p.usage.input_tokens+p.usage.output_tokens:total).toLocaleString()} tokens</span>
 ${state.demo?btn("settings","演示说明","help"):btn("grant",state.credits?.active?"赠额优先":"API 额度","lock",state.credits?.active?"grantOn":"")}</div>`
}
function sidebar(){
 const tabs=[["projects","会话"],["people","通讯录"],["queue","待办"]]
 $("nav").innerHTML=`<div class="navTabs">${tabs.map(([k,name])=>`<button data-do="nav:${k}" class="${nav===k?"on":""}">${name}${k==="queue"?'<span class="count">'+pending().length+'</span>':""}</button>`).join("")}</div>
 <div class="search"><label>${svg("search")}<input type="search" id="filter" placeholder="搜索会话或成员" aria-label="搜索会话或成员" autocomplete="off" value="${esc(search)}"></label>${tool(nav==="people"?"addCard":"plus",nav==="people"?"添加 Agent":"新建会话","plus")}</div>
 <div class="navContent" id="tree"></div>
 <div class="navBottom">${btn("usage","用量统计","chart","navItem")}${btn("settings","连接与设置","settings","navItem")}</div>`
 tree()
}
function person(k,c,action,extra=""){
 const working=state.projects.some(q=>q.working.includes(k))
 const title=working?"工作中":online(c)?"可用":"未登录"
 return `<button class="navItem person ${action.startsWith("open:")&&activePane()?.id===k?"on":""}" data-do="${action}" title="${esc(nameModel(c))} · ${title}">
  ${cardIcon(c)}<span class="cut grow">${esc(c.name)} <span class="muted tiny">· ${esc(c.job)}</span><small>${esc(nameModel(c))}</small>${balance(c,"compact")}</span>
  ${extra||dot(working?"live":online(c)?"good":"warn")}</button>`
}
function tree(){
 const match=s=>s.toLowerCase().includes(search.trim().toLowerCase())
 let ui=""
 if(nav!=="people"){
   const sections=nav==="queue"?[["需要我",q=>q.paused||pending().includes(q)],["正在执行",q=>q.jobs&&!q.paused]]:
      [["科研课题",q=>q.kind==="research"],["群聊",q=>q.kind==="group"],["单聊",q=>q.kind==="direct"]]
   for(const [name,pick] of sections){
     const list=state.projects.filter(q=>pick(q)&&match(q.title))
     const task={"科研课题":"new","群聊":"group","单聊":"directory"}[name]
     if(!list.length&&search)continue
     ui+=`<div class="spread sectionTitle"><span>${name}</span>${task?tool(task,"新建"+name,"plus"):""}</div>`
     if(!list.length)ui+=task?btn(task,task==="new"?"新建研究课题":task==="group"?"发起群聊":"选择成员单聊",task==="new"?"doc":task==="group"?"chat":"me","navItem emptyLink"+(task==="new"&&!p?" on":"")):'<div class="navHelp">暂无任务</div>'
     for(const q of list){
       const active=q.id===p?.id
       ui+=`<button class="navItem ${active?"on":""}" title="${esc(q.title)}" data-do="switch:${q.id}">
        ${svg(q.kind==="research"?"folder":q.kind==="group"?"chat":"me")}<span class="cut grow">${esc(q.title)}<small>${esc(status(q))} · ${q.members.length} 位成员${q.storage==="drive"?" · Drive":""}</small></span>${dot(q.paused?"warn":q.jobs?"live":q.stage==="done"?"good":"muted")}</button>`
     }
   }
 }
 if(nav!=="queue"){
   const roster=nav==="people"||!p?state.contacts:p.team
   ui+=`<div class="spread sectionTitle"><span>${nav==="people"||!p?"我的 Agent":"本会话成员"} · ${Object.keys(roster).length}</span>${tool(nav==="people"||!p?"addCard":"manage","管理成员",p?"filter":"plus")}</div>`
   for(const [k,c] of Object.entries(roster)){
     if(!match(c.name+c.job+c.model))continue
     ui+=person(k,c,nav==="people"||!p?"card:"+k:"open:"+(p.kind==="direct"?"chat":k),nav!=="people"&&p?.votes[k]?tag(p.votes[k].stance,tone(p.votes[k].stance)):"")
   }
 }
 $("tree").innerHTML=ui||'<div class="navHelp">没有匹配结果</div>'
}
function banner(){
 const b=$("banner")
 b.className="sessionBar";b.innerHTML=""
 if(offline){b.innerHTML="暂未连接工作台，正在重试…";return}
 if(state.demo&&p?.id&&!p.queue.length&&!p.paused){
   b.innerHTML='<span class="cut">离线演示 · 发送一句「请继续」即可查看独立发言、回应和汇总。回复与额度均为模拟数据。</span>'+btn("settings","演示说明","help","quiet small");return
 }
 if(p?.recovered){
   b.innerHTML='<span class="cut">已恢复 · 只读 · 历史任务不会执行</span><div class="row">'+(p.sources?.length?btn("history","查看背景","folder","quiet small"):"")+btn("localContinue","在本机续聊","chat","primary small")+'</div>'
   return
 }
 if(state.resident&&["off","authorizing"].includes(state.drive?.state)){
   b.innerHTML='<span class="cut">Server2 常驻 · 创建新会话前需授权 Google Drive</span>'+btn("drive",driveLabel(),"folder","primary small");return
 }
 if(state.archive?.state==="drive_error"||state.drive?.problem||state.drive?.state==="locked"){
   b.innerHTML=`<span class="warn cut">${esc(state.drive.problem||"请重新连接 Drive 恢复云端会话")}</span>${btn("drive","查看 Drive","folder","quiet small")}`;return
 }
 if(state.archive&&!["memory","ready"].includes(state.archive.state)){
   b.innerHTML=`<span class="warn cut">${esc(archiveLabel())} · 新任务等待 Server2</span>${btn("settings","检查连接","settings","quiet small")}`;return
 }
 if(!p)return
 const n=p.queue.length
 const controls=p.stage==="done"?"":p.paused?btn("resume",p.queue.some(j=>j.failure)?"继续未完成项":"继续","play","secondary small"):n?tool("pause","暂停当前会话","pause"):""
 const stop=p.stage==="chat"&&n?tool("stop","停止本轮并取消待发消息","stop"):""
 const info=p.paused?(p.issue||"已暂停"):isResearch()?
   (p.stage==="discuss"?p.queue[0]?.task||"正在讨论":status(p)):n?window.Shots?.progress?.(p,members().length)||p.queue.map(j=>who(j.role)).join("、")+" 正在处理":modeName(p)+" · "+members().length+" 位成员"
 const action=p.paused?"":p.stage==="draft"?btn("edit","审核任务书","doc","primary small"):
    ["review","revise"].includes(p.stage)?btn("open:review","审核方案","review","primary small"):""
 b.innerHTML=`<div class="row cut">${dot(p.paused?"warn":n?"live":"good")}<span class="${p.paused?"warn reason":"cut"}" title="${esc(info)}">${esc(info)}</span></div>
 <div class="row noShrink">${controls}${stop}${action}${pairButton()}${btn("manage",p.kind==="direct"?"交接":isResearch()?"团队":"群设置",p.kind==="direct"?"arrow":"team","small quiet")}</div>`
}
function form(){
 const chosen=setup.members.map(k=>state.contacts[k]).filter(Boolean)
 const servers=Object.values(state.contacts).filter(remote)
 return `<div class="start studioStart">
 <div class="row startLogo">${svg("terminal")} BeagleAgent <span>/</span> ${state.resident?"Server2 + Windows":state.standalone?"本机独立模式":"Windows"}</div>
 <h1>开始协作</h1>
 ${state.standalone?`<button type="button" class="hybridStart" data-do="drive">${svg("folder")}<span class="grow">记忆与备份 <small>${state.drive.state==="ready"?"Drive 已连接 · 已恢复 "+state.drive.recovered+" 个会话":"连接 Drive 或从目录恢复 · 未连接时仅存内存"}</small></span>${svg("next")}</button>`:""}
 <div class="launch"><button data-do="directory">${svg("me")}单聊</button><button data-do="group">${svg("chat")}发起群聊</button>
 <button class="on" data-do="build">${svg("doc")}科研自治</button></div>
 ${state.resident?`<button type="button" class="hybridStart" data-do="resident">${svg("terminal")}<span class="grow">Server2 常驻群聊 <small>本机关机后继续</small></span>${svg("next")}</button>`:""}
 ${servers.length?`<button type="button" class="hybridStart" data-do="mixed">
   ${svg("pc")}<span class="grow">跨机群聊 <small>Windows + Server2</small></span>
   ${dot(servers.every(online)?"good":"warn")}${servers.filter(online).length}/${servers.length} 就绪 ${svg("next")}</button>`:""}
 <div class="editor">
 <label class="question">研究课题<textarea id="topic" autocomplete="off" spellcheck="false" maxlength="2400" placeholder="你希望团队解决什么问题？&#10;例如，如何在不增加样本的前提下降低跨区域预测误差？">${esc(drafts.topic)}</textarea></label>
 <label class="question scope">范围与停止条件 <span class="muted">选填</span><textarea id="scope" autocomplete="off" spellcheck="false" maxlength="3000" placeholder="已有方法、基线、评价指标、实验边界…">${esc(drafts.scope)}</textarea></label>
 <div class="spread submitRow"><div class="cluster">${btn("build",chosen.length+" 人团队"+(setup.pool.length?" + "+setup.pool.length+" 候选":""),"filter","small quiet")}${sourceButton()}</div>
  <button class="primary" data-do="create">请 PI 拟定任务书 ${svg("arrow")}</button></div></div>
 <div class="cluster chips">${setup.members.map(k=>`<button data-do="card:${k}" title="${esc(nameModel(state.contacts[k]))}">${cardIcon(state.contacts[k])}${esc(who(k))}${k===setup.lead?'<span class="roleTag">PI</span>':""}</button>`).join("")}${tool("build","调整研究团队","plus")}</div>
 <p class="hint privacy">${svg("lock")} 由 ${esc(privacy([...setup.members,...setup.pool],state.contacts))} 处理。你锁定任务书后才开始评审，采纳不会执行实验。</p>
 </div>`
}
function roleIntro(id){
 const c=config()[id]
 if(!c)return ""
 const key=icons.includes(c.icon)?c.icon:"pi"
 return `<div class="intro ${key}">
 <div class="spread"><div class="row">${cardIcon(c)}<h2 class="cut">${esc(c.name)}</h2>${tag(level(c.effort))}</div>
  <div class="row"><span class="mono hint">${esc(shortName(c.model))}</span>${canSwitch()?btn("chooseRoute:"+id,"更换模型","filter","quiet small"):""}</div></div>
 ${balance(c,false)}
 <div class="row duty">${svg("terminal")}${esc(c.job)}</div>
 <p>${esc(c.prompt||"按本轮任务独立回复。")}</p>
 <div class="row caption">${dot(online(c)?"good":"warn")}${esc(pathName(c))} · ${online(c)?"已连接":"未就绪"}
 <span class="grow"></span>${!p?btn("card:"+id,"名片","","quiet small")+btn("dm:"+id,"单聊","chat","secondary small"):tag("群内发言")}</div>
 </div>`
}
function message(m,index){
 const name=m.role==="me"?"你":m.role==="system"?"工作台":m.name||who(m.role)
 const route={api:"Windows · OpenAI API",external:"自定义接口",fallback:"已回订阅",budget:"预留不足 · 订阅",rate:"限速 · 订阅",unsupported:"型号受限 · 订阅"}[m.channel]||"订阅"
 const via=m.channel==="api"?route:route+" · "+pathName(m)
 const meta=m.usage?`<span class="messageMeta" title="${esc(m.actual_model||"未返回具体型号")}">${esc(via)} · ${esc(receipt(m))} · ${esc(m.seconds)}s · ${((m.usage.input_tokens||0)+(m.usage.output_tokens||0)).toLocaleString()} tokens</span>`:""
 return `<article class="message ${m.role==="me"?"me":""}"><div class="author">${symbol(m.role)}
 <strong>${esc(name)}</strong><span class="muted">${esc(m.label)}</span>${m.stance?tag(m.stance,tone(m.stance)):""}
 <span class="grow"></span><time>R${esc(String(m.round).padStart(2,"0"))} · ${new Date(m.at*1000).toLocaleTimeString("zh-CN",{hour:"2-digit",minute:"2-digit"})}</time></div>
 <div class="text">${esc(m.text)}</div>${window.Shots?.message(m,index)||""}<div class="spread messageTools">${meta||"<span></span>"}${btn("forward:"+index,m.image_count?"转发文字":"转发","arrow","quiet small")}</div></article>`
}
function transcript(id){
 const all=id==="chat"
 let body=all?"":roleIntro(id)
 if(!p)return body
 if(!p.messages.length&&all){
   const direct=p.kind==="direct"
   const c=p.team[lead()]
   body+=`<div class="opening"><div class="cluster">${members().map(symbol).join("")}</div>
    <h2>${esc(p.title)}</h2><p>${direct?esc(c.job+" · "+nameModel(c)):esc(members().map(who).join("、"))}</p>
    <p>${modeNotes[p.mode]}</p>
    <div class="hint">${svg("lock")} ${esc(privacy(members(),p.team))} · ${esc(archiveLabel())}</div>
    ${direct||p.recovered?"":btn("manage","调整分工","filter","secondary small")}</div>`
 }
 p.messages.forEach((m,index)=>{
   if(all||m.role===id||(m.role==="me"&&(m.targets||[]).includes(id)))body+=message(m,index)
 })
 for(const j of p.queue.filter(j=>all||j.role===id)){
   if(j.failure){
     body+=`<div class="row processing warn">${dot("warn")}<span>${esc(who(j.role))} · ${esc(j.task)} · ${esc(j.failure)}</span></div>`
   }else if(!p.paused||j.running){
     body+=`<div class="row processing">${dot(j.running?"live":"muted")}${esc(who(j.role))} · ${esc(j.task)}${j.running?"中…":"排队中"}${j.running&&j.started?`<span class="mono" data-started="${j.started}"></span>`:""}</div>`
   }
 }
 return body
}
function composer(id,i){
 if(!p||p.recovered||p.stage==="done")return ""
 const direct=p.kind==="direct",all=id==="chat",blind=p.mode==="blind"
 if(blind&&!all)return `<div class="hint blankNote">盲审共享相同原文。${btn("open:chat","到群内发起","chat","small quiet")}</div>`
 const target=direct?who(lead()):all?"团队":who(id)
 const hint=direct?"给 "+target+" 发消息…":blind?"粘贴待盲审的完整原文，仅发送本轮…":all?"输入任务，或 @ 点名成员…":"在群内向 "+target+" 提问…"
 const current=turnOptions[p.id]||{}
 const menu=isResearch()?btn("open:brief","任务书","doc","small quiet"):
  btn("turn",Object.keys(current).length?"已选本轮模型":direct?nameModel(p.team[lead()]):"本轮模型","filter","small quiet")
 const queued=all&&p.outbox?.length?`<div class="outbox">${p.outbox.map(x=>`<div class="row"><span class="hint">待发</span><span class="cut grow">${esc(x.text)}</span>${btn("withdraw:"+x.id,"撤回","","small quiet")}</div>`).join("")}</div>`:""
 const waiting=!isResearch()&&p.queue.length>0
 const stop=waiting?btn("stop","立即停止","stop","danger small stopNow",'title="停止本轮，取消待发消息，保留已返回的发言 · Esc"'):
   isResearch()&&p.queue.length&&!p.paused?btn("pause","暂停讨论","pause","danger small",'title="暂停并保留科研进度 · Esc"'):""
 const send=waiting?
   btn("queue:"+i,"排队","clock","small secondary",disabled(busy||p.paused)+' title="本轮结束后发送 · Ctrl + Shift + Enter"')+
   btn("send:"+i,"打断并发送","send","small primary",disabled(busy)+' title="取消本轮和待发消息，改按新指令讨论 · Ctrl + Enter"'):
   `<span class="hint mono">Ctrl + Enter</span><button class="send" title="发送" aria-label="发送给${esc(target)}" data-do="send:${i}" ${disabled(busy||p.paused)}>${svg("send")}</button>`
 const media=state.screenshots&&window.Shots,k=p.id+id
 return queued+`<div class="composer" ${media?'data-shots="'+esc(k)+'"':""}>${media?'<div class="shotStrip">'+Shots.strip(k)+'</div>':""}<textarea id="say${i}" data-note="${id}" autocomplete="off" spellcheck="false" maxlength="${isResearch()?2000:6000}" rows="2" aria-label="向${esc(target)}发言" placeholder="${waiting?"输入新指令打断本轮，或选择排队…":esc(hint)+(media?" 可粘贴截图":"")}">${esc(notes.get(projectID()+id))}</textarea>
 <div class="spread composeBar"><div class="tools">${media?Shots.picker():""}${!direct&&!blind?btn("mention:"+i,all?"@ 成员":"@ "+target,"","small quiet"):""}${menu}${all&&!blind?sourceButton():""}</div>
 <div class="row turnActions">${stop}${send}</div></div></div>`
}
async function submitMessage(i,queue=false){
 const r=layout[i].id,el=$("say"+i)
 if(!el)return
 const text=el.value.trim(),k=p.id+r,pid=p.id
 const word=text.replace(/[。.!！]+$/u,"").trimEnd().toLowerCase()
 const control=state.controls?.includes(word)&&(p.mode!=="blind"||word.startsWith("/"))
 const prefix=control||r==="chat"||text.toLowerCase().includes("@"+who(r).toLowerCase())?"":"@"+who(r)+" "
 const extra=state.screenshots&&window.Shots?Shots.payload(k):{}
 if(!extra)return
 if(extra.images&&!state.direct_vision)return toast("请先将工作台更新至 0.9.2，再发送截图。")
 if(!text&&!extra.images){el.focus();return}
 if(control&&extra.images)return toast("请将控制指令和截图分开发送。")
 const interrupt=!queue&&!isResearch()&&p.queue.length>0
 const idle=control&&!p.queue.length
 if(idle||await act(interrupt?"interrupt":"say",{text:prefix+(text||"请查看所附截图，说明图中内容和需要关注的问题。"),overrides:turnOptions[pid]||{},...extra})){
   if(extra.images)Shots.clear(k,extra.images)
   if(idle)toast("当前没有正在进行的讨论，未发起新的调用。")
   if(notes.get(k)?.trim()===text)notes.delete(k)
   if(!control)delete turnOptions[pid]
   render()
   const box=$("abc"[i])?.querySelector(".paneBody")
   if(box)box.scrollTop=box.scrollHeight
 }
}
function directory(){
 popup("Agent 通讯录",`<div class="spread"><span class="hint">${esc(archiveLabel())}</span>${btn("addCard","添加 Agent","plus","primary small")}</div>
  <div class="contactList">${Object.entries(state.contacts).map(([k,c])=>`<div class="row">${person(k,c,"card:"+k)}
   ${btn("dm:"+k,"单聊","chat","secondary small")}${tool("card:"+k,"管理 "+c.name,"next")}</div>`).join("")}</div>
   ${actions(btn("group","发起群聊","team","secondary"))}`)
}
function showCard(k){
 const c=state.contacts[k],u=state.usage_by_agent[k]||{}
 if(!c)return toast("名片已移除")
 const active=state.projects.filter(q=>q.members.includes(k))
 popup("成员名片",`<div class="spread"><div class="row cardTitle">${cardIcon(c)}<h2>${esc(c.name)}</h2>${tag(c.job)}</div>${tag(online(c)?"已登录":"未就绪",online(c)?"good":"warn")}</div>
  <p>${esc(c.prompt||"无附加角色指令")}</p><div class="facts">
  ${[["订阅渠道",pathName(c)],["默认模型",nameModel(c)],["会话存储",archiveLabel()],["上下文",c.context==="thread"?"最近 18 条消息":"只看本轮"],["内置技能",skills[c.skill]],["累计尝试 / 上限",(u.attempts||0)+" / "+(c.limit||"不限")],["已完成用量",(u.tokens||0).toLocaleString()+" tokens"]].map(([label,value])=>`<span>${label}</span><b>${esc(value)}</b>`).join("")}</div>
  ${active.length?'<h3>参与的会话</h3>'+active.map(q=>btn("switchFrom:"+q.id,q.title,"chat","navItem")).join(""):""}
  ${actions(btn("remove:"+k,"移除","","quiet"),btn("copy:"+k,"复制","","secondary"),btn("editCard:"+k,"编辑","filter","secondary"),btn("dm:"+k,"发起单聊","chat","primary"))}`)
}
function modelControls(c,k,limitVendor=false){
 const models=catalog(c.engine)
 if(limitVendor&&c.engine==="external")return '<div class="hint">'+esc(nameModel(c))+' · 跨服务切换需单独确认</div>'
 const names=Object.keys(models).filter(m=>!limitVendor||m.split("-")[0]===c.model.split("-")[0])
 const levels=models[c.model]||[]
 return `<div class="modelPair">${select("model"+k,"模型",options(names,c.model,shortName),'data-modelkey="'+k+'"')}
  ${select("effort"+k,"推理档位",options(levels,c.effort,level))}</div>`
}
function cardEditor(k="",duplicate=false){
 const model=Object.keys(state.info.models)[0]
 const c=k?copy(state.contacts[k]):{name:"",job:"",prompt:"",icon:"dev",context:"thread",skill:"none",limit:0,model,effort:(state.info.models[model]||[]).at(-1)}
 if(duplicate)c.name=c.name.slice(0,23)+"-副本"
 newCard=duplicate?"":k
 popup(newCard?"编辑 Agent":duplicate?"复制 Agent":"添加 Agent",`
  <div class="cols">${input("cName","名称",c.name,28,"例如 Atlas")}${input("cJob","职责",c.job,48,"例如 数据复核")}</div>
  <div class="iconChoices">${icons.map(v=>`<label title="${v}"><input type="radio" name="icon" value="${v}" ${c.icon===v?"checked":""}>${cardIcon({icon:v})}</label>`).join("")}
  <span class="grow"></span><span class="hint" id="channelName">${esc(pathName(c))}</span></div>
  ${select("cEngine","运行位置与 CLI",options(["local",...Object.keys(state.info.server2||{})],c.engine||"local",k=>routes[k]))}
  <div id="routeModels">${modelControls(c,"card")}</div>${field("cPrompt","角色指令",3,1800,c.prompt)}
  <div class="cols">${select("cSkill","内置技能",options(Object.keys(skills),c.skill,x=>skills[x]))}${select("cContext","普通会话上下文",options(["thread","turn"],c.context,x=>x==="thread"?"最近 18 条":"仅本轮"))}</div>
  ${input("cLimit","工作台累计调用上限 · 0 为不限",String(c.limit),3)}
  <p class="hint">角色和模型用于新会话，调整群成员时会同步名片。调用上限跨会话即时生效，失败或中止的尝试也会占用次数。仅限文字，不开放文件或终端。</p>
  ${actions(cancel(),btn("saveCard","保存成员","check","primary"))}`)
}
function canSwitch(){
 return p&&!p.recovered&&state.model_discovery&&["chat","draft"].includes(p.stage)&&!p.queue.length&&!p.outbox?.length
}
function providerDialog(slot="-"){
 if(state.demo)return settings()
 const labels=state.info.external?.labels||{}
 const items=Object.entries(labels).map(([key,label])=>'<div class="service spread"><b>'+esc(label)+'</b>'+btn("disconnectProvider:"+slot+":"+key,"断开","","quiet small")+'</div>').join("")
 popup("自定义模型服务",items+'<p>连接 Kimi、DeepSeek 等兼容 Chat Completions 的服务。地址和密钥仅留在本次 Windows 进程。退出后需重新连接。</p>'+
  input("providerName","服务名称","",32,"例如 DeepSeek")+
  input("providerURL","接口根地址","",260,"https://…/v1")+
  '<label class="field">API Key（本机服务可留空）<input type="password" id="providerKey" autocomplete="off" spellcheck="false" maxlength="600"></label>'+
  '<label class="providerConsent"><input id="providerConfirm" type="checkbox">我已核对服务地址和计费。现在只读取模型列表，选用后才会发送讨论内容，费用由该服务决定。</label>'+
  actions(btn(slot==="-"?"settings":"chooseRoute:"+slot,"返回","","quiet"),btn("connectProvider:"+slot,"连接并读取模型","refresh","primary")))
}
async function providerAction(action,slot,key){
 if(busy)return
 const data=action==="connect"?{action,label:valueOf("providerName"),url:valueOf("providerURL"),secret:valueOf("providerKey"),confirmed:$("providerConfirm").checked}:{action,key}
 if(action==="connect"&&!data.confirmed)return fail("请先核对地址并确认。")
 busy=true
 const marker=$("providerKey")
 marker.value=""
 try{
   const status=await api("/provider",data)
   state.info.external=status
   if(marker.isConnected&&dialog.open){
     if(slot&&slot!=="-"&&action==="connect")switchModel(slot,Object.keys(status.labels).at(-1))
     else providerDialog(slot)
   }
 }catch(e){fail(e.message)}
 finally{busy=false}
}
function switchModel(k,preferred){
 if(!canSwitch()||!p.team[k])return fail("请等本轮结束后再更换。")
 const c=p.team[k],ext=state.info.external||{},choices=[]
 function add(id,title,engine,filter,available){
   const models=Object.keys(catalog(engine)).filter(filter)
   if(available&&models.length)choices.push({id,title,engine,models})
 }
 add("pc","本机 · Codex","local",m=>m.startsWith("gpt-"),state.info.ready)
 add("google","本机 · Antigravity","local",m=>!m.startsWith("gpt-"),state.info.agy?.ready)
 for(const [key,v] of Object.entries(state.info.server2||{}))add(key,routes[key],key,()=>true,v.ready)
 for(const [key,label] of Object.entries(ext.labels||{}))add(key,"自定义 · "+label,"external",m=>m.startsWith("ext:"+key+":"),ext.ready)
 const current=choices.find(v=>v.engine===(c.engine||"local")&&v.models.includes(c.model))
 const selected=preferred||current?.id||choices[0]?.id
 popup("更换模型 · "+c.job,'<div class="grantBox"><div class="spread"><b>'+esc(c.name)+'</b><span class="mono hint">'+esc(nameModel(c))+'</span></div><div class="hint">仅影响本会话之后的发言。保留职责、历史与项目背景。</div></div>'+
  select("chooseRoute","运行位置与服务",options(choices.map(v=>v.id),selected,id=>choices.find(v=>v.id===id).title))+
  '<div id="chooseModels" class="modelPair"></div>'+input("chooseName","会话内称呼",c.name,28)+
  '<div id="chooseNotice"></div>'+actions(btn("providers:"+k,"连接其他服务","plus","secondary"),cancel(),btn("confirmModel:"+k,"应用到本会话","check","primary",disabled(!choices.length))))
 const dropdown=$("chooseRoute")
 function update(){
   const route=choices.find(v=>v.id===dropdown.value)
   if(!route){$("chooseNotice").textContent="暂无已连接服务，可先添加连接。";return}
   const best=route.models.find(m=>m.match(/^claude-opus-\d/))||route.models[0]
   const model=route===current?c.model:best
   dropdown.dataset.engine=route.engine
   $("chooseModels").innerHTML=select("chooseModel","模型",options(route.models,model,shortName))+select("chooseEffort","推理档位","")
   function refresh(){
     const m=valueOf("chooseModel"),levels=catalog(route.engine)[m]||[]
     $("chooseEffort").innerHTML=options(levels,m===c.model?c.effort:levels.at(-1),level)
     const custom=route.engine==="external"
     const display=custom?serviceName(m):m.startsWith("claude-")?"Claude":m.startsWith("gemini-")?"Gemini":"Codex"
     if(c.icon==="critic"||c.icon==="gemini")$("chooseName").value=m===c.model?c.name:display.replace(/\s/g,"").slice(0,28)
     $("chooseNotice").innerHTML=custom?'<label class="providerConsent"><input id="consentExternal" type="checkbox">允许 '+esc(display)+' 在本会话后续发言时接收必要的对话和背景。可能单独计费，不使用现有订阅额度。</label>':'<p class="hint">已连接的 CLI 将处理本会话所需的上下文。切换本身不会发送消息。</p>'
   }
   $("chooseModel").onchange=refresh
   refresh()
 }
 dropdown.onchange=update
 update()
}
async function saveModel(member){
 const engine=$("chooseRoute").dataset.engine,external_confirmed=!!$("consentExternal")?.checked
 if(engine==="external"&&!external_confirmed)return fail("请选择是否授权这个服务接收本会话内容。")
 if(!engine||!$("chooseModel"))return fail("请先连接服务。")
 if(await act("set_model",{member,engine,model:valueOf("chooseModel"),effort:valueOf("chooseEffort"),name:valueOf("chooseName"),external_confirmed},true)){
   delete turnOptions[p.id]
   render()
   toast("已更换本会话模型，未发起讨论。")
 }
}
function turnModels(){
 popup("仅本轮使用",members().map(k=>{
   const c={...p.team[k],...turnOptions[p.id]?.[k]}
   return `<div class="turnRow"><div class="spread"><b class="row">${cardIcon(c)}${esc(c.name)}</b>${canSwitch()?btn("chooseRoute:"+k,"更换模型","filter","small quiet"):""}</div>${modelControls(c,k,true)}</div>`
 }).join("")+'<p>仅允许切换同厂商模型。下一次发送后恢复会话默认模型。</p>'+actions(cancel(),btn("applyTurn","本轮应用","check","primary")))
}
function startGroup(kind){
 returnTo=kind
 if(kind==="research")editGroup=copy(setup)
 else if(kind==="manage")editGroup={title:p.title,lead:p.lead,mode:p.mode,members:members(),pool:[]}
 else editGroup={title:"",mode:"auto",members:Object.keys(state.contacts).slice(0,5),lead:Object.keys(state.contacts)[0],pool:[]}
 groupDialog()
}
function groupDialog(){
 const g=editGroup,research=g.mode==="research",manage=returnTo==="manage"
 const roster=manage?{...state.contacts,...p.team}:state.contacts
 const modes=Object.keys(state.modes).filter(v=>!["direct","research"].includes(v))
 const titles={lead:research?"PI":"负责人",builder:"方法设计",verifier:"独立核验"}
 const desired=research?["lead","builder","verifier"]:["lead"]
 const used=new Set()
 for(const role of desired){
   if(!g.members.includes(g[role])||used.has(g[role]))g[role]=g.members.find(k=>!used.has(k))
   used.add(g[role])
 }
 const people=Object.entries(roster).map(([k,c])=>{
    const selected=g.members.includes(k),choice=selected?"member":g.pool.includes(k)?"pool":"off"
    const toggle=research?`<select aria-label="${esc(c.name)} 参与方式" data-membership="${k}">${options(["member","pool","off"],choice,x=>({member:"固定",pool:"候选",off:"不参与"})[x])}</select>`:
     `<input type="checkbox" aria-label="选择 ${esc(c.name)}" data-membership="${k}" ${selected?"checked":""}>`
    return `<label title="${esc(pathName(c))}" class="memberLine ${choice==="off"?"inactive":""}">${cardIcon(c)}<span class="grow cut">${esc(c.name)} <span class="hint">· ${esc(c.job)}</span></span>
    ${online(c)?dot("good"):tag("未就绪","warn")}
    <span class="hint modelName cut">${esc(nameModel(c))}</span>${toggle}</label>`
 }).join("")
 const modeControls=research?"":`<div class="cols">${input("gTitle","群名称",g.title,64,"输入群名称")}${select("gMode","协作方式",options(modes,g.mode,v=>state.modes[v]))}</div>`
 const name=k=>fullName(roster[k])
 popup(research?"配置科研团队":manage?"群设置":"发起群聊",`
   ${modeControls}<p class="modeNote">${modeNotes[g.mode]}</p>
   ${state.resident?`<p class="hint">${[...g.members,...g.pool].every(k=>remote(roster[k]))?"全员在 Server2，本机断开后继续。":"跨机协作。Windows 离线时，涉及本机的步骤等待重连。"}</p>`:""}
   <div class="spread"><h3>参与成员 · ${g.members.length} 人</h3><span class="hint">${research?g.pool.length+" 位候选":"2 – 8 人"}</span></div>
   <div class="memberList">${people||"请先到通讯录添加成员。"}</div>
   <div class="assignments">${desired.map(v=>select("g"+v,titles[v],options(g.members,g[v],name),'data-position="'+v+'"')).join("")}</div>
   ${research?'<p class="hint">至少四位固定成员。除上面三个岗位外，其余负责质疑方法。PI 和核验使用最高档。锁定后，PI 可从候选中邀请专家参与。</p>':""}
   <p class="hint">${manage?"会采用最新名片。新增成员可在后续调用中看到本群最近的对话。":""}材料交给 ${esc(privacy([...g.members,...g.pool],roster)||"所选服务")} 处理。</p>
   ${actions(cancel(),btn("applyGroup",research?"应用团队":manage?"保存群设置":"创建群聊","check","primary"))}`)
}
function readGroup(){
 if($("gTitle"))editGroup.title=valueOf("gTitle")
 if($("gMode"))editGroup.mode=valueOf("gMode")
 for(const el of dialog.querySelectorAll("[data-position]"))editGroup[el.dataset.position]=el.value
}
async function saveGroup(){
 readGroup()
 const g=editGroup
 if(g.mode==="research"){
   if(g.members.length<4||g.members.length+g.pool.length>8)return fail("请选择至少 4 位固定成员。含候选在内最多 8 人。")
   if(new Set([g.lead,g.builder,g.verifier]).size!==3)return fail("PI、方法设计、独立核验必须分配给不同成员。")
   setup=copy(g);closeModal();standardLayout();render()
   return
 }
 if(!g.title)return fail("请填写群名称。")
 if(g.members.length<2||g.members.length>8)return fail("请选择 2 至 8 位成员。")
 if(returnTo==="manage")delete turnOptions[p.id]
 await act(returnTo==="manage"?"configure":"open_chat",g,true)
}
function manage(){
 if(!p)return startGroup("research")
 if(p.recovered)return localContinue()
 if(isResearch()){
   const list=members().map(k=>person(k,p.team[k],"inspect:"+k,tag(k===lead()?"PI":p.builder===k?"设计":p.verifier===k?"核验":"质疑"))).join("")
   popup("课题团队",list+'<p>课题按创建时的成员和模型配置运行，候选专家只由 PI 在锁定时选入。需要换团队时可新建课题。</p>'+actions(btn("newFrom","新建课题","plus","secondary")))
 }else if(p.queue.length)toast("请先等待或停止当前任务，再调整成员。")
 else if(p.kind==="direct"){
   popup("交接单聊",'<p>选择接手成员，保留同一段对话。下一次发送会把上下文交给接手方。此操作本身不调用模型。</p>'+
    Object.entries(state.contacts).map(([k,c])=>person(k,c,"handoff:"+k,tag(pathName(c)))).join(""))
 }else startGroup("manage")
}
function forward(index){
 const m=p.messages[index]
 const targets=state.projects.filter(q=>!q.recovered&&q.id!==p.id&&q.stage!=="done")
 forwarded={text:"引用 "+m.name+" 的发言\n"+m.text.replaceAll("@","＠")+"\n\n",source:p.id}
 popup("转发到其他会话",`<div class="quote">${esc(m.text)}</div><p>只把这条消息放进目标会话的草稿，你确认发送后才会交给模型。</p>
 ${targets.length?targets.map(q=>btn("to:"+q.id,q.title+" · "+modeName(q),"chat","navItem")).join(""):"<p>暂时没有其他会话。请先新建单聊或群聊。</p>"}`)
}
function usage(){
 const totals=Object.values(state.usage_by_agent)
 const total=k=>totals.reduce((n,x)=>n+x[k],0).toLocaleString()
 popup("工作台累计用量",`<div class="counters">${[["尝试调用",total("attempts")],["完整回复",total("completed")],["总 tokens",total("tokens")],["会话数",state.projects.length]].map(([k,v])=>`<div><span class="hint">${k}</span><b>${v}</b></div>`).join("")}</div>
  ${state.credits?`<div class="spread service"><span>本次 API 估算用量　$${state.credits.estimated.toFixed(4)}</span>${btn("grant","API 额度","lock","secondary small")}</div>`:""}
  ${Object.entries({...state.contacts,...(p?.team||{})}).map(([k,c])=>{const u=state.usage_by_agent[k]||{};return `<div class="service"><div class="spread"><span class="row">${cardIcon(c)}${esc(c.name)}</span><span class="hint">${u.attempts||0} / ${c.limit||"不限"} 次</span><b>${(u.tokens||0).toLocaleString()} tokens</b></div>${balance(c,true)}</div>`}).join("")}
  <p>额度约每 15 分钟更新，可在「连接与设置」重新检测。当前会话使用的模型优先显示。同一账号共享额度，请勿将百分比相加。调用次数和 token 用量单独统计。</p>`)
}
function help(){
 popup("工作台帮助",'<p>从通讯录发起独立单聊，或创建群聊。在群设置中邀请、移除成员或更换负责人。成员面板的发言在群内可见。</p>'+
  '<p>用 @ 点名成员，按 Ctrl + Enter 发送。通过面板加号打开成员，拖动分隔线调整大小。</p>'+
  '<h3>打断讨论</h3><p>单聊或群聊进行时，在输入框按 Esc 或点「立即停止」会结束本轮，保留已有发言并取消全部待发消息。也可单独发送「先不讨论了」或 /stop。盲审只识别斜杠指令，不解析点名。</p>'+
  '<p>有新指令时，Ctrl + Enter 会打断本轮并发送。Ctrl + Shift + Enter 会排队。想稍后继续可点顶栏的暂停键，科研任务可使用「暂停讨论」保留审批进度。已发出的请求仍可能消耗额度。</p>'+
  Object.entries(state.modes).map(([k,v])=>`<h3>${v}</h3><p>${modeNotes[k]}</p>`).join(""))
}
async function studioAction(cmd,arg,more,i){
 switch(cmd){
  case "phone":return openPairing()
  case "phoneCreate":return phoneCreate()
  case "phoneRevoke":return phoneAdmin("revoke",arg)
  case "phoneOff":return phoneAdmin("stop")
  case "notices":noticesDialog();break
  case "enableNotices":case "disableNotices":await setNotices(cmd==="enableNotices");break
  case "chooseRoute":switchModel(arg);break
  case "deviceLogin":case "openBackup":case "retryDevice":await deviceAction(cmd);break
  case "localContinue":localContinue();break
  case "forkMemory":case "forkCloud":await act("local_continue",{confirmed:true,cloud:cmd==="forkCloud"},true);break
  case "providers":providerDialog(arg);break
  case "connectProvider":await providerAction("connect",arg);break
  case "disconnectProvider":await providerAction("disconnect",arg,more);break
  case "confirmModel":await saveModel(arg);break
  case "plus":popup("新建会话",btn("directory","从通讯录发起单聊","me","navItem")+(state.resident?btn("resident","Server2 常驻群聊","terminal","navItem")+btn("mixed","跨机群聊","pc","navItem"):"")+btn("group","自选群聊","team","navItem")+btn("newFrom","科研自治课题","doc","navItem")+btn("addCard","添加 Agent","plus","navItem"));break
  case "newFrom":closeModal();await trigger("new");break
  case "directory":directory();break
  case "group":startGroup("group");break
  case "resident":{
    const joined=["s2_codex","s2_claude","s2_agy"].filter(k=>state.contacts[k])
    returnTo="group"
    editGroup={mode:"discussion",members:joined,lead:joined[0],pool:[],title:"Server2 常驻讨论"}
    groupDialog()
    break
  }
  case "mixed":{
   const ids=Object.keys(state.contacts),preferred=["pi","s2_codex","s2_agy","s2_claude"]
   const joined=preferred.filter(k=>state.contacts[k]&&online(state.contacts[k]))
   if(!joined.some(k=>remote(state.contacts[k]))) {
     const available=ids.find(k=>remote(state.contacts[k])&&online(state.contacts[k]))
     if(available)joined.push(available)
   }
   if(!joined.some(k=>!remote(state.contacts[k]))) {
     const available=ids.find(k=>!remote(state.contacts[k])&&online(state.contacts[k]))
     if(available)joined.unshift(available)
   }
   if(!joined.some(k=>remote(state.contacts[k]))||!joined.some(k=>!remote(state.contacts[k]))){settings();break}
   returnTo="group"
   editGroup={mode:"discussion",members:joined,lead:joined[0],pool:[],title:"跨机讨论"}
   groupDialog()
   break
  }
  case "build":startGroup("research");break
  case "applyGroup":await saveGroup();break
  case "manage":manage();break
  case "inspect":closeModal();navigate(arg);break
  case "switchFrom":closeModal();await load(arg);break
  case "addCard":cardEditor();break
  case "card":showCard(arg);break
  case "editCard":cardEditor(arg);break
  case "copy":cardEditor(arg,true);break
  case "remove":popup("移除成员",'<p>从通讯录移除 '+esc(state.contacts[arg].name)+'。已有会话保留原成员快照及发言。</p>'+actions(cancel(),btn("removeOK:"+arg,"确认移除","","danger")));break
  case "removeOK":if(await act("delete_contact",{contact:arg},true))directory();break
  case "saveCard":{
   const card={name:valueOf("cName"),job:valueOf("cJob"),prompt:valueOf("cPrompt"),icon:dialog.querySelector('input[name="icon"]:checked').value,
    engine:valueOf("cEngine"),model:valueOf("modelcard"),effort:valueOf("effortcard"),skill:valueOf("cSkill"),context:valueOf("cContext"),limit:Number(valueOf("cLimit"))}
   if(!Number.isInteger(card.limit)||card.limit<0)return fail("调用上限请输入 0 到 999 的整数。")
   if(await act("save_contact",{card,contact:newCard},true))directory()
   break
  }
  case "dm":
  case "handoff":{
   const c=state.contacts[arg]
   if(await act(cmd==="dm"?"open_chat":"configure",{members:[arg],mode:"direct",lead:arg,title:c.name},true)){
     delete turnOptions[p.id];render();$("say0")?.focus()
   }
   break
  }
  case "turn":turnModels();break
  case "applyTurn":{
   const t={}
   for(const k of members()){
     if(p.team[k].engine==="external")continue
     const model=valueOf("model"+k),effort=valueOf("effort"+k)
     if(model!==p.team[k].model||effort!==p.team[k].effort)t[k]={model,effort}
   }
   turnOptions[p.id]=t;closeModal();render();break
  }
  case "forward":forward(i);break
  case "to":{
   closeModal();await load(arg)
   if(p?.id!==arg||p.stage==="done")return true
   const note=p.id+"chat"
   const text=(notes.get(note)||"")+forwarded.text
   if(text.length>(isResearch()?2000:6000))return toast("消息超过目标会话输入上限，请选取较短的内容。")
   notes.set(note,text);navigate("chat",0,true);$("say0")?.focus();break
  }
  case "withdraw":await act("withdraw",{queued:arg});break
  case "stop":await act("stop_turn");break
  case "create":{
   if(!drafts.topic.trim()){$("topic")?.focus();toast("请填写研究课题。");break}
   if(setup.members.length<4||[setup.lead,setup.builder,setup.verifier].some(k=>!setup.members.includes(k))){startGroup("research");break}
   if(await act("open_chat",{...setup,topic:drafts.topic.trim(),scope:drafts.scope.trim(),sources:sourceDrafts}))sourceDrafts=[]
   break
  }
  default:return false
 }
 return true
}
document.addEventListener("change",e=>{
 const el=e.target
 if(el.id==="cEngine"){
   const engine=el.value,models=catalog(engine),model=Object.keys(models)[0]
   if(!model){$("routeModels").textContent="此 CLI 暂无可确认的模型，请先重新检测。";return}
   const c={engine,model,effort:models[model].includes("high")?"high":models[model].at(-1)}
   $("routeModels").innerHTML=modelControls(c,"card")
   $("channelName").textContent=pathName(c)
 }
 if(el.dataset.modelkey){
   const engine=el.dataset.modelkey==="card"?valueOf("cEngine"):p?.team[el.dataset.modelkey]?.engine
   const levels=catalog(engine)[el.value]
   $("effort"+el.dataset.modelkey).innerHTML=options(levels,levels.at(-1),level)
   if($("channelName"))$("channelName").textContent=pathName({engine,model:el.value})
 }
 if(el.dataset.membership||el.id==="gMode"){
   const top=dialog.scrollTop
   readGroup()
   if(el.dataset.membership){
     const k=el.dataset.membership,g=editGroup
     const choice=el.type==="checkbox"?(el.checked?"member":"off"):el.value
     g.members=g.members.filter(v=>v!==k);g.pool=g.pool.filter(v=>v!==k)
     if(choice==="member")g.members.push(k)
     if(choice==="pool")g.pool.push(k)
   }
   groupDialog();dialog.scrollTop=top
 }
})
window.addEventListener("hashchange",()=>{
 if(state?.drive?.transport==="rclone"&&location.hash==="#drive"&&!dialog.open)driveDialog()
 const target=location.hash.match(/^#(?:phone|chat)\/([a-f0-9]{16})$/)?.[1]
 if(state&&!busy&&!dialog.open){
   if(target)load(target)
   if(location.hash==="#usage")usage()
 }
})
paths.phone="M8 2h8a2 2 0 0 1 2 2v16a2 2 0 0 1-2 2H8a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2M10 5h4m-3 14h2"
function balance(c,full){
 const engine=c.engine||"local",local=engine==="local"
 const agy=/^(claude|gemini)-/.test(c.model)
 const shared=local&&!agy&&state.info.shared_codex
 const bucket=local&&(!shared||state.standalone)?(agy?state.info.agy:state.info):state.info.server2?.[shared?"codex":engine]
 const meter=bucket?.quota||{},source=shared?"Server2 · Codex":pathName(c)
 const group=engine==="agy"||local&&agy?(c.model.startsWith("gemini-")?"gemini":"3p"):""
 const windows=(meter.windows||[]).filter(w=>!w.group||w.group===group||engine==="claude"&&c.model.startsWith("claude-"+w.group))
 const stamp=(t,opt)=>new Date(t*1000).toLocaleString("zh-CN",opt||{hour:"2-digit",minute:"2-digit"})
 const at=meter.checked?" · "+stamp(meter.checked)+" 查询":""
 if(full==="compact"){
  const summary=windows.map(w=>{
   const reset=w.reset&&w.reset*1000<=Date.now()
   const duration=w.minutes===10080?"7天":w.minutes&&w.minutes%60===0?w.minutes/60+"h":w.minutes?w.minutes+"m":"本期"
   return '<span class="'+(reset||w.left<15?"warn":"good")+'">'+esc(duration)+' '+(reset?"待刷新":esc(w.left)+"%")+'</span>'
  }).join(" · ")
  const fallback=engine==="external"?"未提供余额":!bucket?.ready?"离线":!meter.checked?"查询中":"暂未返回"
  return '<small class="quotaSmall" title="'+esc(source+at)+'">'+(summary?"剩余 "+summary:"额度 "+fallback)+(shared?" · S2 共享":"")+'</small>'
 }
 const rows=windows.map(w=>{
  const expired=w.reset&&w.reset*1000<=Date.now()
  const label=(["opus","sonnet"].includes(w.group)?w.group+" ":"")+(w.minutes===10080?"7 天":w.minutes&&w.minutes%60===0?w.minutes/60+" 小时":w.minutes?w.minutes+" 分钟":"本期")
  const reset=w.reset?" · "+stamp(w.reset,{month:"numeric",day:"numeric",hour:"2-digit",minute:"2-digit"})+" 重置":""
  return '<span class="quotaBit" title="'+esc(label+reset)+'">'+esc(label)+' <strong class="'+(expired||w.left<15?"warn":"good")+'">'+(expired?"待刷新":esc(w.left)+"%")+'</strong>'+(full?esc(reset):"")+'</span>'
 }).join("")
 const reason=engine==="external"?"兼容接口未提供余额":!bucket?.ready?"通道离线":!meter.checked?"等待读取":shared&&state.standalone?"暂未收到共享额度，请在 8794 工作台查看":engine==="claude"?"CLI 暂未回报，可在 Claude Code 查看 /usage":"未取得订阅窗口"
 return '<div class="quotaLine"><span class="hint">'+(full?esc(source)+" · ":"")+(rows?"剩余":"额度")+'</span>'+(rows||'<span>'+reason+'</span>')+'<span class="hint">'+(shared?"与 Server2 Codex 共享":engine==="external"?"":"同账号共享")+esc(at)+'</span></div>'
}
function pairButton(){
 return state.mobile_access&&p&&["research","group"].includes(p.kind)?btn("phone","手机续聊","phone","small secondary"):""
}
function phoneSettings(){
 if(!state.mobile_access)return ""
 return '<div class="service spread"><div><b>跨设备连接</b><div class="hint">扫码进入当前群聊 · 管理已连接设备</div></div>'+btn("phone","手机续聊","phone","secondary")+'</div>'
}
let pairing=null
function clearPairing(){
 if(pairing)clearTimeout(pairing.timer)
 pairing=null
}
dialog.addEventListener("close",()=>{if(!dialog.open)clearPairing()})
function openPairing(){
 clearPairing()
 const eligible=p&&["research","group"].includes(p.kind)
 pairing={id:eligible?p.id:"",title:eligible?p.title:"",qr:null,serial:0,slot:""}
 popup("跨设备连接",'<div id="phoneAdmin">正在检查 Server2 的手机入口…</div>')
 phoneAdmin("list")
 return true
}
async function phoneCreate(){
 if(!$("pairOK")?.checked){fail("请确认只授权自己使用的设备。");return true}
 await phoneAdmin("start",null,true)
 return true
}
async function phoneAdmin(action,device,create=false){
 const box=pairing
 if(!box||!dialog.open||!$("phoneAdmin"))return true
 clearTimeout(box.timer)
 const serial=++box.serial
 if(action!=="list"||create)$("phoneAdmin").innerHTML='<p class="hint">正在更新临时 HTTPS 入口，请稍候…</p>'
 try{
   const r=await api("/phone",{action,device,confirm:action==="start"||action==="issue",id:box.id})
   if(box!==pairing||serial!==box.serial||!dialog.open||!$("phoneAdmin"))return true
   if(r.ready&&create)return phoneAdmin("issue")
   const pending=r.devices.find(d=>d.pending&&d.id===box.id)
   if(r.qr&&pending){box.qr=r.qr;box.slot=pending.device}
   const active=r.devices.find(d=>d.device===box.slot&&!d.pending)
   if(!pending||pending.device!==box.slot)box.qr=null
   const qr=box.qr
   const status=r.starting?"连接中":r.ready?"临时入口在线":"未开启"
   const checked=$("pairOK")?.checked
   const top='<div class="spread"><b class="cut">'+esc(box.title||"设备管理")+'</b>'+tag(status,r.ready?"good":"muted")+'</div>'
   const code=qr?'<div class="pairCenter"><svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+qr.size+' '+qr.size+'" shape-rendering="crispEdges" role="img" aria-label="一次性手机配对二维码"><path d="'+esc(qr.path)+'"/></svg><h3>用手机相机扫码进入原会话</h3><small>仅限一次 · '+Math.ceil(pending.ttl/60)+' 分钟内有效 · 请勿转发或截图</small><p class="hint">新地址可能需要约一分钟生效。若手机提示找不到域名，请稍后重扫这个码。</p></div>':""
   const success=active?'<p class="good">手机已连接 · '+esc(active.device.slice(-6))+'。可在手机收藏当前页面。</p>':""
   const consent=box.id&&!qr&&!r.starting?'<label class="providerConsent"><input type="checkbox" id="pairOK" '+(checked?"checked":"")+'>仅授权我的设备查看、发言、打断和审核所选会话。Cloudflare 会处理通信，临时地址重启后改变。配对有效 7 天，可随时撤销。</label>'+btn("phoneCreate",r.ready?"生成一次性二维码":"开启临时入口并生成二维码","phone","primary"):""
   const devices=r.devices.map(d=>'<div class="spread service"><div class="cut"><b>'+esc(d.title)+'</b><div class="hint">'+esc(d.pending?"待扫码":"设备 · "+d.device.slice(-6))+" · "+(d.ttl>=3600?Math.ceil(d.ttl/3600)+" 小时":Math.ceil(d.ttl/60)+" 分钟")+"后到期"+'</div></div>'+btn("phoneRevoke:"+d.device,d.pending?"取消":"撤销","close","quiet small")+'</div>').join("")
   $("phoneAdmin").innerHTML=top+(r.problem?'<p class="warn">'+esc(r.problem)+'</p>':"")+code+success+
      (r.starting?"<p>正在等待 Cloudflare 分配临时地址…</p>":box.id?"":"<p>先打开原群聊或科研课题，再生成配对码。这里不能授权单聊。</p>")+consent+
      (devices?"<h3>配对与设备</h3>"+devices:"")+'<p class="hint">只有选中的会话可见。电脑关机后，Server2 可以继续回应。本机成员等待电脑上线。关闭入口会撤销全部配对。</p>'+
      actions(cancel(),r.ready||r.starting?btn("phoneOff","关闭入口并撤销全部","power","danger"):"")
   if(r.starting||qr||pending)box.timer=setTimeout(()=>phoneAdmin("list",null,create),2300)
 }catch(e){
   if(box===pairing&&$("phoneAdmin"))$("phoneAdmin").innerHTML='<p class="warn">'+esc(e.message)+'</p>'+btn("phone","重新检查","refresh","secondary")
 }
 return true
}
window.Shots?.init(toast,async (index,number)=>{
 const id=p.id,response=await api("/image",{id,index,number})
 return p?.id===id?response:null
})
load()
checkClientVersion()
window.addEventListener("focus",checkClientVersion)
document.addEventListener("visibilitychange",checkClientVersion)
setInterval(checkClientVersion,60000)
setInterval(timers,1000)
setInterval(()=>load(projectID(),true,true),1500)
