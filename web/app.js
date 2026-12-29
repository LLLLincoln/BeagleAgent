"use strict";
const $=id=>document.getElementById(id)
const esc=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]))
const paths={
 grid:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
 chat:"M21 12a9 9 0 0 1-13 8l-5 1 1-5a9 9 0 1 1 17-4z M8 10h8m-8 4h5",
 brief:"M6 3h8l5 5v13H5V3h1M14 3v6h5M9 13h6m-6 4h4",
 lab:"M9 3h6m-5 0v7L4 19q-1 2 1.5 2h13q2.5 0 1.5-2l-6-9V3M8 14h8",
 check:"M20 12v7a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h10M8 11l4 4 10-11",
 archive:"M3 4h18v5H3zM5 9v11h14V9m-9 4h4",
 box:"M3 6l9-4 9 4-9 4-9-4zm0 0v12l9 4 9-4V6m-9 4v12",
 settings:"M9.5 4l.7-2h3.6l.7 2 2.5 1.5 2-.5 2 3-1.5 2v4l1.5 2-2 3-2-.5-2.5 1.5-.7 2h-3.6l-.7-2L7 18.5l-2 .5-2-3 1.5-2v-4L3 8l2-3 2 .5z M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0",
 down:"M6 9l6 6 6-6",right:"M9 5l7 7-7 7",arrow:"M4 12h16m-6-6 6 6-6 6",close:"M5 5l14 14M19 5L5 19",
 plus:"M12 4v16M4 12h16",pause:"M8 5v14m8-14v14",play:"M6 4l14 8-14 8z",
 bell:"M3 17h18l-2-4V9a7 7 0 1 0-14 0v4zM10 20q2 3 4 0",
 pin:"M14 3l7 7m-8-6-6 8H3l9 9v-4l8-6M8 16l-5 5",
 lock:"M5 10h14v11H5zM8 10V7a4 4 0 1 1 8 0v3m-4 4v3",
 clock:"M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0M12 7v5l3 2",
 send:"M12 20V4m-7 7 7-7 7 7",at:"M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0m0-4v6c0 5 6 2 5-3a9 9 0 1 0-5 9",
 monitor:"M3 4h18v13H3zM8 21h8m-4-4v4",server:"M3 4h18v6H3zM3 14h18v6H3zM7 7h1m-1 10h1",
 chart:"M3 19h18M6 15v-5m6 5V5m6 10v-7",menu:"M4 6h16M4 12h16M4 18h16",
 ok:"M4 12l5 5L20 6",history:"M3 11a9 9 0 1 1 2 7m-2-13v6h6m3-4v5l4 2",copy:"M9 9h12v12H9zM5 15H3V3h12v2",quote:"M3 12l7-6v4h4q7 0 7 9-3-5-7-5h-4v4z",
 slash:"M8 20L16 4",dots:"M5 12h.2M12 12h.2M19 12h.2",
 book:"M12 6Q8 3 2 5v14q6-2 10 1 4-3 10-1V5q-6-2-10 1v14"
}
const icon=(n,size=17)=>`<svg class="icon" aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.75"><path d="${paths[n]}"/></svg>`
const roles={pi:["Scout","科研 PI"],dev:["Patch","算法工程师"],critic:["Maple","方法评审"],check:["Iris","独立核验"],me:["你","研究负责人"]}
const animals={
 dev:'<path fill="#829db5" d="M11 21Q3 5 21 13Q31 9 40 13Q57 5 50 24C62 51 1 54 11 21Z"/><path fill="#f6fcff" d="M10 22L29 29L50 21C57 54 1 50 10 22Z" stroke="none"/><path fill="#384958" d="M11 29Q17 15 28 26Q27 36 14 34ZM49 29Q43 15 32 26Q33 36 46 34Z"/><path fill="#4284bf" d="M15 15Q27 1 43 13L47 18L18 19L9 17Z"/><path fill="#273539" d="M27 33h6l-3 3Z"/><path d="M27 39l3-3 3 3M20 26v2m20-2v2" stroke="#171f27" stroke-width="2.7"/>',
 critic:'<path fill="#e7894b" d="M12 25L10 9Q11 6 23 15Q30 12 37 15Q49 6 50 9L48 25L53 32L30 48L7 32Z"/><path fill="#fff3dc" stroke="none" d="M8 32Q24 28 30 39Q36 28 52 32L30 47Z"/><path d="M16 15l4 3-4 2Zm28 0-4 3 4 2Z" fill="#673831"/><path d="M18 27l5 1m14 0 5-1" stroke-width="2.5"/><path d="M27 37h6l-3 3Z" fill="#272523"/>',
 check:'<path fill="#9276ba" d="M10 18L8 9L20 15Q30 11 40 15L52 9L50 18Q58 48 30 49Q2 48 10 18Z"/><path fill="#ede6ff" d="M19 40Q31 33 41 40Q33 53 19 40Z" stroke="none"/><circle cx="21" cy="28" r="10.5" fill="#fff8e7"/><circle cx="39" cy="28" r="10.5" fill="#fff8e7"/><circle cx="22" cy="28" r="3.6" fill="#352943"/><circle cx="38" cy="28" r="3.6" fill="#352943"/><path d="M27 34l3 5 3-5-3-2Z" fill="#f0ad39"/>'
}
function avatar(r,sz=""){
 const face=r==="pi"?'<img src="/beagle.svg" alt="">':r==="me"?"我":`<svg viewBox="0 0 60 56" aria-hidden="true"><g stroke="#312c30" stroke-width="1.65" stroke-linejoin="round" stroke-linecap="round">${animals[r]}</g></svg>`
 return `<span class="avatar ${r} ${sz}">${face}</span>`
}
const landscape=`<svg class="land" viewBox="0 0 300 132" preserveAspectRatio="xMaxYMax meet" aria-hidden="true">
<defs><linearGradient id="fade"><stop stop-color="white" stop-opacity="0"/><stop offset="44%" stop-color="white"/></linearGradient><mask id="veilLand"><rect width="300" height="140" fill="url(#fade)"/></mask></defs>
<g mask="url(#veilLand)">
<circle cx="237" cy="43" r="22" fill="#f3cd83"/>
<path fill="#d2e6d7" d="M0 106L81 63L94 68L131 45L173 68L220 51L260 74L300 47V140H0Z"/>
<path fill="#abd1bc" d="M0 112L80 74L120 88L187 38L223 71L236 66L300 97V145H0Z"/>
<path fill="#e6efe1" d="M154 63L187 38L211 60L193 53L186 60L178 54L170 62L165 59Z"/>
<path fill="#7eb49d" d="M42 141L161 78L180 83L224 63L248 76L270 66L300 48V145Z"/>
<path fill="#519782" d="M86 138Q156 87 198 98T300 73V142Z"/>
<path fill="#347d69" d="M170 141L226 114L260 108L300 90V145Z"/>
<path d="M187 38V16" stroke="#326757" stroke-width="1.7"/><path d="M188 16l17 5-17 6z" fill="#d57747"/>
<path d="M68 133Q195 92 189 85T175 70L187 40" fill="none" stroke="#fffcdd" stroke-width="1.7" stroke-dasharray="3 5" stroke-linecap="round"/>
<g fill="#276e5b">${[236,258,272,282,298].map((x,i)=>`<path transform="translate(${x} ${121-i*3}) scale(${.55+i*.13})" d="M-2 5v-10h-9l6-10h-4l6-9h-3l6-13 6 13H3l6 9H5l6 10H2V5Z"/>`).join("")}</g>
<g fill="none" stroke="#588273" stroke-width="1.6" stroke-linecap="round"><path d="M120 25q5-1 7 3 2-4 7-5M146 35q4-1 6 2 1-3 4-3M103 41q3 0 5 2 2-3 6-3"/></g></g></svg>`
const pages={chat:["chat","团队讨论"],brief:["brief","研究任务书"],runs:["lab","实验记录"],review:["check","审批中心"],memory:["archive","项目记忆"]}
const stateNames={draft:"待锁定",discuss:"讨论中",review:"待审批",run:"运行中",report:"待录入",final:"待终审",done:"已结束",revise:"待修改",external:"独立评审"}
const btn=(action,text,cls="btn",name="",args="")=>`<button type="button" class="${cls}" data-act="${action}" ${args}>${name?icon(name,16):""}${text}</button>`
const mini=(a,n,title,cls="")=>btn(a,"","mini "+cls,n,`title="${title}" aria-label="${title}"`)
const tag=(t,cls="")=>`<span class="label ${cls}">${esc(t)}</span>`
const dot=on=>`<i class="statusdot ${on?"":"off"}"></i>`
const stat=t=>["draft","review","final","revise","report"].includes(t)
const stamp=t=>new Date(t*1000).toLocaleTimeString("zh-CN",{hour:"2-digit",minute:"2-digit",hour12:false})
const num=n=>n.toFixed(3)
const item=(name,v)=>`<div class="item"><span class="key">${name}</span><p class="grow">${esc(v)}</p></div>`
const online=r=>p.nodes[r]==="hub"||p.online
let p,S,view="chat",busy=false,loading=false,access="",newDraft={},toastTimer,seenTicket,modalProject
const stage=()=>p.paused?"已暂停":stateNames[p.stage]
const reviewers=["dev","critic","check"]
const everyone=["pi",...reviewers]
function needsPeer(){
 if(p.online)return false
 if(p.stage==="run")return p.step===2&&!online("check")
 if(p.stage==="review")return reviewers.some(r=>!online(r))
 return ["external","discuss"].includes(p.stage)&&reviewers.some(r=>!online(r)&&!p.votes[r])
}
const draftText={}
function notify(text){
 if(!$("toast"))return
 if($("dialog").open){$("warning").textContent=text;return}
 $("toast").hidden=false;$("toast").textContent=text
 clearTimeout(toastTimer);toastTimer=setTimeout(()=>$("toast").hidden=true,3200)
}
async function api(path,body){
 const res=await fetch(path,{method:body?"POST":"GET",headers:{"X-Beagle":"workspace","Content-Type":"application/json","X-Access":access},
    cache:"no-store",credentials:"omit",body:body?JSON.stringify(body):undefined})
 const data=await res.json()
 if(res.status===403){if(!$("pass"))show("连接研究工作台",field("pass","Hub 访问口令","","password")+'<div class="actions">'+btn("unlock","连接","primary")+'</div>')}
 if(!res.ok)throw Error(data.error)
 return data
}
function accept(state,scroll=false){
 if(state.unchanged||!$("shell"))return
 const changed=p?.id!==state.project.id
 if(changed)view="chat"
 const old=$("thread")
 const pinned=old&&old.scrollHeight-old.scrollTop-old.clientHeight<60
 const keep=old?.scrollTop||0
 const input=$("message"),focused=input&&input===document.activeElement
 if(p&&input)draftText[p.id]=input.value
 S=state;p=S.project
 side();topbar();right()
 if(view==="chat"){
   if(changed||!old)$("main").innerHTML=chat()
   else { $("chatHead").innerHTML=chatHead();$("heroWrap").innerHTML=hero() }
   $("thread").innerHTML=thread()
   $("thread").scrollTop=(scroll||(!changed&&pinned)||(changed&&p.seq>1))?$("thread").scrollHeight:changed?0:keep
   if(focused&&!changed)$("message").focus()
 }else if(!($("main").contains(document.activeElement)&&document.activeElement.matches("input,textarea,select")))page()
}
async function refresh(id,full=false){
 if(busy||loading||$("pass"))return
 loading=true
 const current=S?.rev
 try{
   const data=await api("/state?id="+(id||p?.id||"")+"&rev="+(full?"":current||""))
   if(!busy&&S?.rev===current)accept(data)
 }catch(e){notify(e.message==="Failed to fetch"?"无法连接 Hub，请确认服务正在运行。":e.message)}
 finally{loading=false}
}
async function change(action,extra={},stay=false){
 if(busy)return
 if($("dialog").open&&modalProject&&p.id!==modalProject){notify("项目已切换，请重新打开。");return}
 busy=true
 try{
   const token=$("dialog").open&&seenTicket?seenTicket:{ticket:p.ticket,seq:p.seq}
   const next=await api("/action",{...extra,action,id:p.id,...token})
   if(action==="say"&&$("message"))$("message").value=""
   if(!stay)closeModal()
   if(stay)seenTicket={ticket:next.project.ticket,seq:next.project.seq}
   accept(next,action==="say"||action==="approve"||action==="lock"||action==="revise")
   return true
 }catch(e){notify(e.message);return false}
 finally{busy=false}
}
function side(){
 $("side").innerHTML=`<div class="brand"><img alt="" src="/beagle.svg"><b>BeagleAgent</b></div>
   <button class="project" data-act="projects"><span class="folder">${icon("grid",16)}</span><span class="truncate grow" style="text-align:left">${esc(p.brief.title)}</span>${icon("down",14)}</button>
   <div class="sectionLabel">工作空间</div>
   <nav>${Object.entries(pages).map(([k,[i,n]])=>btn("go:"+k,n+(k==="review"&&stat(p.stage)?'<span class="badge">1</span>':""),"nav "+(k===view?"active":""),i)).join("")}</nav>
   <div class="sectionLabel teamLabel spread">研究团队 <span>4</span></div>
   <div>${everyone.map(r=>btn("person:"+r,avatar(r,"sm")+`<span class="name">${roles[r][0]}</span><small>${roles[r][1]}</small>${dot(online(r))}`,"person")).join("")}</div>
   <div class="grow" style="min-height:16px"></div>
   ${btn("settings","节点与设置","nav","settings")}
   <button class="profile" data-act="settings">${avatar("me","sm")}<span class="grow"><b>研究负责人</b><small>${S.server?"服务器工作区":"本地体验 · 仅内存"}</small></span>${icon("right",14)}</button>`
}
function topbar(){
 $("top").innerHTML=mini("menu","menu","工作空间","mobile")+`<div class="breadcrumb"><span class="crumb muted">工作空间</span><span class="crumb">${icon("right",13)}</span>
 <button class="mobile home" data-act="go:chat" aria-label="回到团队讨论"><img src="/beagle.svg" alt=""></button>
 <button data-act="projects" class="projectTitle"><strong class="mobile">BeagleAgent</strong><span class="truncate">${esc(p.brief.title)}</span></button></div>
 <div class="grow"></div><button data-act="settings" class="mode">${dot(!p.paused)}${S.server?"服务器模式":"仅内存体验"}</button>
 ${mini("go:review","bell","查看审批","hideSmall")}${btn("new",'<span>新建项目</span>',"btn","plus")}`
}
function chatHead(){
 const action={review:"查看提案",draft:"核对任务书",final:"审核结果",external:"提交评审",report:"录入结果",revise:"修改提案",done:"项目记忆"}[p.stage]
 const waiting=needsPeer()&&!p.paused
 return `<div class="line"><h1>团队讨论</h1><span class="muted fine hideSmall">${everyone.filter(online).length} 位在线</span></div>
 <div class="line">${p.stage!=="done"?btn("pause",p.paused?"继续协作":"暂停协作","headBtn",p.paused?"play":"pause"):""}
 ${btn(waiting?"settings":"decision",waiting?"等待节点 · 连接":action||stage(),"narrow primary")}${mini("settings","dots","协作设置","desktop")}</div>`
}
function hero(){
 const b=p.brief
 return `<button class="hero" data-act="go:brief"><span class="heroCopy"><span class="heroLabel">${icon("pin",14)} 置顶任务书 <em>${p.version?icon("lock",12)+" v1."+(p.version-1)+" 已锁定":"待确认"}</em></span>
 <strong class="truncate">${esc(b.topic)}</strong><span class="sub truncate">${p.base?p.base.areas.length+" 个区域　/　目标 RMSE ≤ "+esc(b.target)+"　/　固定数据划分":esc(b.scope)}</span></span>${landscape}</button>`
}
function chat(){
 return `<div class="chat"><div class="chatHead spread" id="chatHead">${chatHead()}</div>
 <div id="heroWrap">${hero()}</div><div id="thread" role="log" aria-label="协作讨论"></div>
 <div class="composeWrap"><div class="composer"><textarea id="message" rows="2" maxlength="3000" aria-label="发言" autocomplete="off" spellcheck="false" placeholder="加入讨论，或输入 @ 提及成员…">${esc(draftText[p.id]||"")}</textarea>
 <div class="line">${mini("mention","at","提及成员")}${mini("commands","slash","快捷指令")}
 <span class="grow"></span><span class="helper hideSmall">Enter 发送 · Shift + Enter 换行</span>${btn("send","","send","send",'aria-label="发送"')}</div></div></div></div>`
}
function thread(){
 return `<div class="separator">${p.brief.kind==="lab"?"本地规则协作 · "+esc(p.source):"自定义课题 · 人工回填评审"}</div>`+
 p.messages.map((m,i)=>`<article class="msg">${avatar(m.who)}<div class="grow"><div class="by"><strong>${roles[m.who][0]}</strong>
 <small>${roles[m.who][1]}</small>${m.tag?tag(m.tag,/保留|待审批|阻断|待复核/.test(m.tag)?"gold":m.tag==="记录查询"?"dim":""):""}<time>${stamp(m.at)}</time></div>
 <p>${esc(m.text)}</p></div>${btn("quote:"+i,"引用","quote","quote")}</article>`).join("")
}
function votes(){
 const agents=Object.keys(p.votes),values=Object.values(p.votes)
 if(p.stage==="external")return '<div class="votes">'+agents.length+' / 3 已提交</div>'
 if(!agents.length)return ""
 return `<div class="votes"><div class="stack">${agents.map(r=>avatar(r,"tiny")).join("")}</div><span>${["支持","保留意见","阻断"].map(k=>[k,values.filter(v=>v.stance===k).length]).filter(q=>q[1]).map(([k,n])=>n+" "+k).join(" · ")}</span></div>`
}
function decision(){
 const b=p.brief,st=p.stage
 const desc={
 draft:["确认总任务书","先检查范围和停止条件，锁定后开始评审。","查看任务书"],
 discuss:["独立审核中","三位成员分别评估方法和数据。","查看进度"],
 external:["收集独立评审","复制评审任务，回填三方意见。","提交评审"],
 review:[p.idea,p.base?`校准系数 ${p.alpha}，只运行一次。模型与数据划分保持不变。`:"仅授权一次提案中的实验。","查看提案"],
 run:["区域校准实验","授权已锁定，正在计算并独立复核。","查看实验"],
 report:["等待实验记录","本轮已获授权，请提交外部执行结果。","录入结果"],
 revise:["需要修改提案","现有意见暂未满足提交条件。","查看意见"],
 final:["本轮结果待审核",p.reason,"查看成果"],done:["研究已结束",p.reason,"查看记录"]}[st]
 const waiting=needsPeer()
 const canDecideHere=st==="review"&&view==="review"
 const act=p.paused?"pause":waiting?"settings":canDecideHere?"confirmApprove":"decision"
 return `<section class="box decision"><div class="spread"><span class="eyebrow">${icon("clock",16)} ${p.paused?"已暂停":waiting?"等待节点":stat(st)?"等待你的审批":stage()}</span><small>${st==="draft"?"草案":"R"+String(p.draft).padStart(2,"0")}</small></div>
 <h2>${esc(desc[0])}</h2><p>${esc(desc[1])}</p>${votes()||'<div style="height:14px"></div>'}
 ${btn(act,(p.paused?"继续协作":waiting?"连接节点":canDecideHere?"核对批准内容":desc[2])+icon("arrow",16),"primary block")}</section>`
}
function metrics(){
 const t=p.result||p.base
 if(!t)return ""
 const max=Math.max(...t.areas.map(v=>v.rmse),.000001)
 return `<section class="box"><div class="spread"><h3 class="line">${icon("chart")} ${p.result?"实验结果":"基线表现"}</h3>
 ${btn("go:runs","详情"+icon("right",12),"fine muted")}</div>
 <div class="metricrow spread"><span><span class="metric">${num(t.rmse)}</span> <small>RMSE</small></span>${tag("目标 ≤ "+p.brief.target,"dim")}</div>
 ${t.areas.map(r=>`<div class="chartrow ${r.rmse===max?"high":""}"><span class="truncate">${esc(r.name)}</span><div class="track"><i style="width:${100*r.rmse/max}%"></i></div><strong>${num(r.rmse)}</strong></div>`).join("")}
 <div class="footnote">${t.count} 条验证样本 · 越低越好</div></section>`
}
function nodes(){
 return `<div class="node">${icon("server")}<span class="grow">${S.server?"Hub 服务器":"研究服务器 · 模拟"}</span>${dot(true)}<small>在线</small></div>
 <div class="node">${icon("monitor")}<span class="grow">个人电脑 · 模拟</span>${dot(p.online)}<small>${p.online?"在线":"离线"}</small></div>`
}
function right(){
 $("inspector").innerHTML=`<div class="sideHead spread"><h2 class="sideTitle">项目概览</h2>${tag(stage(),stat(p.stage)?"gold":"dim")}</div>
 ${decision()}${metrics()}<section class="box"><div class="spread" style="margin-bottom:7px"><h3>运行节点</h3>${btn("settings","管理","fine green")}</div>${nodes()}</section>
 <div class="line muted fine" style="justify-content:center">${icon("lock",13)} ${S.server?"记录保存在 Hub":"仅内存 · 无云端调用"}</div>`
}
