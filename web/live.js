"use strict";
// Shared icons and avatar illustrations are in app.js. This page only talks to the live room.
const statusNames={writing:"PI 拟稿中",draft:"待锁定",discuss:"讨论中",review:"待审核",revise:"有阻断意见",done:"已结束"}
const tasks={pi:"拟定任务书，汇总分歧，形成唯一待审方案。",dev:"提出具体方法、对照和最小改动。",critic:"挑战假设，指出反例与潜在混杂因素。",check:"核查证据、指标、停止条件和研究边界。"}
const steps=["提出方法","交叉评审","汇总修订","独立表决","人工审核"]
const currentLabel=()=>p.paused?"已暂停":statusNames[p.stage]
const primary=(action,text,i="")=>btn(action,text,"primary",i)
const actions=(...buttons)=>'<div class="actions">'+buttons.join("")+'</div>'
const para=s=>'<p class="prose">'+esc(s)+'</p>'
const info=(s,warn=false)=>'<div class="note'+(warn?' gold':'')+'">'+esc(s)+'</div>'
const read=id=>$(id).value.trim()
const teamName=r=>roles[r][0]
const effortLabel=v=>({medium:"Medium",high:"High",xhigh:"Extra High",max:"Max"})[v]||v
const summary=t=>t.model.replace("gpt-","GPT-")+" · "+effortLabel(t.effort)
const details=(title,text)=>'<h3>'+esc(title)+'</h3>'+para(text)
const pill=(s,warn=false)=>tag(s,warn?"gold":"")
const field=(id,title,placeholder,rows,max,val="")=>`<label class="field">${title}<textarea rows="${rows}" id="${id}" spellcheck="false" autocomplete="off" maxlength="${max}" placeholder="${esc(placeholder)}">${esc(val)}</textarea></label>`
let teamSetup=null,promptDraft={topic:"",scope:""},selected="",pageMode="chat",offline=false,exited=false
const unsent={}
let previewToken=null
const roomChannel=typeof BroadcastChannel==="function"?new BroadcastChannel("beagle-live"):null
if(roomChannel)roomChannel.onmessage=e=>{if(e.data==="exit")goodbye()}

function closeModal(){
 const dialog=$("dialog")
 if(dialog.open)dialog.close()
 dialog.replaceChildren()
 previewToken=null
}
function popup(title,body){
 const dialog=$("dialog")
 previewToken=p?{id:p.id,seq:p.seq,ticket:p.ticket,round:p.round}:null
 dialog.innerHTML=`<div class="dialogHead spread"><h2 id="dialogTitle">${esc(title)}</h2>${mini("close","close","关闭")}</div>
 <div class="dialogBody">${body}<div role="alert" class="alert" id="warning"></div></div>`
 if(!dialog.open)dialog.showModal()
 dialog.scrollTop=0
}
async function requestRoom(url,body){
 const r=await fetch(url,{method:body?"POST":"GET",cache:"no-store",credentials:"omit",
   headers:{"Content-Type":"application/json","X-Beagle":"workspace","X-Access":access},body:body?JSON.stringify(body):undefined})
 if(r.status===403){
   popup("连接工作台",'<label class="field">访问口令<input type="password" id="key" autocomplete="off"></label>'+actions(primary("auth","连接")))
   throw Error("请检查本机工作台访问口令。")
 }
 const result=await r.json()
 if(!r.ok)throw Error(result.error)
 return result
}
function retain(){
 if($("topic"))promptDraft={topic:$("topic").value,scope:$("scope").value}
 if(p&&$("message"))unsent[p.id]=$("message").value
}
function render(data,force=false){
 if(exited||data.unchanged)return
 retain()
 const old=p,position=$("thread"),y=position?.scrollTop||0
 const bottom=!position||position.scrollHeight-position.scrollTop-position.clientHeight<80
 if(!teamSetup||!Object.keys(teamSetup).length)teamSetup=structuredClone(data.defaults)
 const changed=old?.id!==data.project?.id
 S=data;p=data.project;selected=p?.id||""
 if(changed||pageMode==="review"&&(p?.queue.length||!["review","revise","done"].includes(p?.stage)))pageMode="chat"
 renderNav()
 renderInspector()
 if(!p){
   if(!old&&$("topic")&&!force)return
   startScreen()
 }else if(pageMode==="chat"){
   if(!position||changed||force)chatScreen()
   $("liveHead").innerHTML=chatHeading()
   $("pin").innerHTML=pin()
   $("thread").innerHTML=messages()
   const threadView=$("thread")
   threadView.scrollTop=(bottom||changed||force)?threadView.scrollHeight:y
   $("inputZone").hidden=p.stage==="done"
   $("message").disabled=p.paused
 }else{
   $("main").innerHTML=reviewScreen()
 }
}
async function syncRoom(id=selected,force=false){
 if(busy||exited||$("key")||loading&&!force)return
 const rev=S?.rev
 loading=true
 try{
   const data=await requestRoom("/room?id="+encodeURIComponent(id)+"&rev="+(force?"":rev||""))
   if(!busy&&(force||S?.rev===rev&&selected===id))render(data,force)
   if(offline){offline=false;notify("已恢复连接。")}
 }catch(err){
   if(!offline)notify(err.message==="Failed to fetch"?"本机服务已断开，正在等待连接。":err.message)
   offline=true
 }finally{loading=false}
}
async function act(action,extra={}){
 if(busy||exited)return
 const target=previewToken||{id:p?.id||"",ticket:p?.ticket,seq:p?.seq,round:p?.round}
 busy=true
 try{
   const data=await requestRoom("/talk",{action,...target,...extra,rev:S.rev})
   if(data.exiting){roomChannel?.postMessage("exit");goodbye();return}
   if(action==="say"&&$("message"))$("message").value=""
   if(["lock","revise","say","resume"].includes(action))pageMode="chat"
   closeModal()
   render(data,action==="check")
   if(action==="create"){promptDraft={topic:"",scope:""};teamSetup=structuredClone(S.defaults)}
   if(action==="say"){$("thread").scrollTop=$("thread").scrollHeight;$("message").focus()}
   if(action==="check")notify(S.info.ready?"已确认 ChatGPT 登录。":S.info.error)
 }catch(e){notify(e.message==="Failed to fetch"?"与工作台的连接中断。":e.message)}
 finally{busy=false}
}
function renderNav(){
 const pref=p?.team||teamSetup
 $("side").innerHTML=`<div class="brand"><img alt="" src="/beagle.svg"><b>BeagleAgent</b></div>
 ${btn("new","新建课题","btn block","plus")}
 <div class="sectionLabel teamLabel">研究课题</div>
 <div class="projectList">${S.projects.map(q=>btn("switch:"+q.id,`<span class="truncate grow">${esc(q.title)}</span>${stat(q.stage)||q.paused?'<span class="badge">1</span>':""}`,"nav "+(p?.id===q.id?"active":""),"chat")).join("")||'<p class="fine muted emptySide">提交课题后，在这里切换讨论。</p>'}</div>
 <div class="sectionLabel teamLabel spread">Codex 团队 <span>4</span></div>
 ${everyone.map(r=>btn("member:"+r,avatar(r,"sm")+'<span class="grow"><b>'+teamName(r)+'</b><small>'+roles[r][1]+'</small></span>'+(p?.queue.some(j=>j.role===r&&j.running)?dot(true):icon("right",13)),"person", "",'title="'+esc(pref[r]?summary(pref[r]):"模型未就绪")+'"')).join("")}
 <div class="grow"></div>${btn("settings","连接与设置","nav","settings")}
 <button class="profile" data-act="settings">${avatar("me","sm")}<span class="grow"><b>研究负责人</b><small>仅内存 · 本机工作台</small></span>${icon("right",14)}</button>`
 $("top").innerHTML=mini("menu","menu","工作空间","mobile")+`<div class="mobile compactLogo"><img src="/beagle.svg" alt="">BeagleAgent</div>
 <div class="breadcrumb hideSmall"><span class="muted">科研工作台</span>${icon("right",13)}<span class="truncate">${esc(p?.title||"新建课题")}</span></div>
 <div class="grow"></div>${btn("settings",dot(S.info.ready)+(S.info.ready?"Codex 已连接":"检查登录"),"mode")}
 ${p?mini("new","plus","新建课题","mobile"):""}${mini("settings","settings","连接与设置","desktop")}`
}
function startScreen(){
 $("main").innerHTML=`<section class="intro">
   <div class="hero welcome"><div class="heroCopy"><span class="heroLabel">${icon("chat",15)} Codex CLI  ·  四人研究组</span>
   <h1>今天想研究什么？</h1><p>从你的问题开始，先由 Scout 拟定任务书。</p></div>${landscape}</div>
   <div class="intake">
   ${S.info.ready?"":info(S.info.error,true)+actions(btn("check","重新检查登录"))}
   ${field("topic","研究课题","描述你想解决的问题。可以贴一段方法、观察到的现象，或者一个想验证的假设。",4,2400,promptDraft.topic)}
   ${field("scope",'已有结果与边界 <small>可选</small>',"哪些数据、方法或实验不能改变？已有基线和停止条件是什么？",3,3000,promptDraft.scope)}
   <div class="spread intakeTeam"><h3>参与讨论</h3>${btn("models","调整模型","fine green","settings")}</div>
   <div class="teamPills">${everyone.map(r=>btn("member:"+r,avatar(r,"sm")+'<span><b>'+teamName(r)+'</b><small>'+roles[r][1]+'</small></span>',"memberPill")).join("")}</div>
   <div class="submitLine">${icon("lock",16)}<span class="grow">仅通过 ChatGPT 订阅发送给 Codex<br>先拟稿一次，确认锁定后才开始讨论</span>
   ${btn("create","请 PI 拟定任务书"+icon("arrow",16),"primary","",S.info.ready?"":"disabled")}</div></div>
   <p class="fine muted footnote">工作台只在内存中保留课题和回复。关闭服务后无法恢复。</p></section>`
}
function renderInspector(){
 const pref=p?.team||teamSetup
 const flow=p?'<div class="box"><h3>讨论进度</h3>'+["PI 拟稿","你锁定任务书",...steps].map((a,i)=>{
    const t=p.stage==="writing"?0:p.stage==="draft"?1:p.stage==="done"?7:2+p.step
    return '<div class="phase '+(i<t?"complete":i===t?"now":"")+'"><span>'+(i<t?icon("ok",13):i+1)+'</span>'+a+'</div>'
 }).join("")+'</div>':`<div class="box how"><h3>从课题到方案</h3>
 ${[["01","你锁定任务书","确认目标、研究边界和停止条件。"],["02","团队交叉评审","先提出方法，再互相质疑与修订。"],["03","你审核唯一方案","保留三方投票和异议，实验由你决定。"]].map(([n,t,d])=>'<div class="howRow"><span>'+n+'</span><div><b>'+t+'</b><p>'+d+'</p></div></div>').join("")}</div>`
 $("inspector").innerHTML=`<div class="sideHead spread"><h2 class="sideTitle">${p?"本轮概览":"团队配置"}</h2>${pill(p?currentLabel():"仅讨论",p&&(p.paused||stat(p.stage)))}</div>
 ${p?'<div class="box decision">'+nextAction()+'</div>':""}
 ${flow}<div class="box"><div class="spread"><h3>模型分工</h3>${btn("models",p?"查看":"调整","fine green")}</div>
 ${everyone.map(r=>btn("member:"+r,avatar(r,"sm")+'<span class="grow"><b>'+teamName(r)+'</b><small>'+esc(pref[r]?summary(pref[r]):"待检查")+'</small></span>',"modelRow")).join("")}</div>
 ${p?'<div class="box"><h3>用量统计</h3>'+usageText()+'</div>':""}
 <div class="line fine muted">${icon("lock",15)} 本机 CLI · 禁用 API Key 回退</div>`
}
function usageText(){
 return '<p class="descrip">已完成 '+p.calls+' 次调用<br>输入 '+p.usage.input_tokens.toLocaleString()+' · 输出 '+p.usage.output_tokens.toLocaleString()+' tokens</p>'
}
function nextAction(){
 if(p.paused)return info(p.issue||"已暂停，未完成的发言需恢复后重试。",true)+actions(primary("resume","恢复讨论","play"))
 if(p.queue.length)return '<h3>正在协作</h3>'+p.queue.map(j=>'<div class="phase now">'+avatar(j.role,"tiny")+esc(teamName(j.role)+" · "+j.task)+'</div>').join("")+btn("pause","暂停讨论","btn block","pause")
 if(p.stage==="draft")return '<h3>请核对研究边界</h3><p>可编辑任务书，确认后再组织评审。</p>'+btn("brief","核对并锁定","primary block","lock")
 if(p.stage==="done")return info(p.decision)+actions(btn("review","查看记录"))
 if(pageMode==="review")return '<h3>第 '+p.round+' 轮评审</h3><p>审核决定仅适用于当前版本。</p>'+btn("chat","返回讨论","primary block","chat")
 return '<h3>第 '+p.round+' 轮评审</h3><p>'+Object.values(p.votes).map(v=>v.stance).join(" · ")+'</p>'+btn("review","查看唯一方案","primary block","check")
}
function pin(){
 return `<button class="hero" data-act="brief"><span class="heroCopy"><span class="heroLabel">${icon("pin",14)} 研究任务书 · ${p.stage==="writing"?"拟定中":p.stage==="draft"?"待确认":"已锁定"}</span>
 <strong class="truncate">${esc(p.title)}</strong><span class="sub truncate">第 ${p.round} 轮　/　${currentLabel()}　/　只讨论，不执行实验</span></span>${landscape}</button>`
}
function chatHeading(){
 return `<h1>团队讨论</h1><div class="line">${p.paused?primary("resume","恢复讨论","play"):p.queue.length?btn("pause","暂停讨论","btn","pause"):p.stage==="draft"?primary("brief","核对任务书","lock"):primary("review","查看方案","check")}</div>`
}
function chatScreen(){
 $("main").innerHTML=`<div class="chat"><div class="chatHead spread" id="liveHead"></div><div id="pin"></div>
 <div id="thread" role="log" aria-label="团队讨论"></div>
 <div id="inputZone" class="composeWrap"><div class="composer">
 <textarea id="message" maxlength="2000" rows="2" aria-label="发言" autocomplete="off" spellcheck="false" placeholder="问 Scout，或 @Maple、@Iris、@all 加入讨论…">${esc(unsent[p.id]||"")}</textarea>
 <div class="line">${mini("mention","at","提及成员")}<span class="grow"></span><small class="hideSmall">每位被提及的成员独立调用一次 · Enter 发送</small>${btn("say","","send","send",'aria-label="发送"')}</div>
 </div></div></div>`
}
function messages(){
 let html='<div class="separator">真实 Codex 会话 · ChatGPT 订阅</div>'
 for(const m of p.messages){
   html+=`<article class="msg">${avatar(m.role)}<div class="grow"><div class="by"><strong>${roles[m.role][0]}</strong>${pill(m.stance||m.label,["保留意见","阻断"].includes(m.stance))}
   <small>${m.model?esc(summary(m)):"研究负责人"}</small><time>${stamp(m.at)}</time></div><p>${esc(m.text)}</p></div></article>`
 }
 if(p.paused)return html+info(p.issue||"当前讨论已暂停。",true)
 if(p.queue.length)return html+p.queue.map(j=>`<div class="line incoming">${avatar(j.role,"sm")}<b>${teamName(j.role)}</b> ${esc(j.task)} · ${j.running?"正在思考":"排队中"} <i></i></div>`).join("")
 if(p.stage==="done")return html
 return html+actions(p.stage==="draft"?primary("brief","编辑并锁定任务书","lock"):primary("review","审核本轮方案","check"))
}
function reviewScreen(){
 const block=p.stage==="revise",end=p.stage==="done"
 return `<div class="panel"><div class="spread">${btn("chat","‹ 返回讨论","green")} ${pill(currentLabel(),block)}</div>
 <h1 class="reviewTitle">第 ${p.round} 轮 · 方案审核</h1>
 ${p.decision?info(p.decision):""}
 <div class="box">${details("唯一方案",p.proposal||"未形成方案。")}</div>
 <h2>独立表决</h2>
 ${reviewers.map(r=>{const v=p.votes[r];return v?`<div class="box"><div class="line">${avatar(r,"sm")}<b>${teamName(r)}</b>${pill(v.stance,v.stance!=="支持")}</div>${para(v.text)}</div>`:""}).join("")}
 ${block?info("存在阻断项或支持不足，请退回修订。",true):""}
 <details class="box"><summary>查看已锁定的任务书</summary>${para(p.brief)}</details>
 ${p.history.map(h=>'<details class="box"><summary>第 '+h.round+' 轮 · 已退回</summary>'+para(h.proposal)+para(h.note)+'</details>').join("")}
 ${end?actions(btn("chat","返回讨论"),primary("new","新建课题")):actions(btn("end","结束讨论","btn danger"),btn("revise","退回修订"),block?"":primary("confirm","采纳方案","ok"))}</div>`
}
function settingsPanel(){
 popup("连接与设置",
   '<div class="spread"><h3>Windows Codex CLI</h3>'+pill(S.info.ready?"ChatGPT 已登录":"尚未连接",!S.info.ready)+'</div>'+
   para(S.info.version||S.info.error)+
   info("使用现有 ChatGPT 账户。不会读取 API Key、购入额度或切换到其他供应商。订阅用量与其他客户端共享，账户的额外点数设置仍由 OpenAI 管理。")+
   (p?usageText():"")+actions(btn("check","重新检查登录"))+
   '<hr>'+details("仅内存保存","网页和终端共享本机内存。Codex 使用临时会话，运行数据库和诊断目录指向经核验的内存盘。Windows 需要本机 WSL 提供 /dev/shm。断开网页后讨论继续，退出服务后项目不可恢复。")+
   '<hr>'+details("讨论权限","只发送本课题的文本与讨论上下文。禁止执行实验、读取项目文件和使用外部工具。不会连接 SSH、学校服务或 Google Drive。")+
   actions(btn("exit","清空内存并退出","btn danger"),primary("close","完成")))
}
function profileForm(role){
 const pref=(p?.team||teamSetup)[role]
 const header='<div class="line">'+avatar(role,"sm")+'<b>'+teamName(role)+'</b><small>'+roles[role][1]+'</small></div>'
 if(!pref)return header+info("请重新检查 Codex CLI 登录。",true)
 if(p)return header+para(summary(pref)+"　"+tasks[role])
 const opts=(vals,active,fn=x=>x)=>vals.map(s=>'<option value="'+esc(s)+'" '+(s===active?"selected":"")+'>'+esc(fn(s))+'</option>').join("")
 return '<div class="pref" data-role="'+role+'">'+header+
   '<div class="prefGrid"><select aria-label="'+teamName(role)+' 模型" id="model-'+role+'">'+opts(Object.keys(S.info.models),pref.model)+'</select>'+
   '<select aria-label="'+teamName(role)+' 推理档位" id="effort-'+role+'" '+(["pi","check"].includes(role)?"disabled":"")+'>'+
   opts(S.info.models[pref.model]||[],pref.effort,effortLabel)+'</select></div></div>'
}
function configure(role){
 const list=role?[role]:everyone
 popup(role?teamName(role)+" · "+roles[role][1]:"团队模型分工",
  info(p?"当前课题的分工已确定。新建课题可调整模型。":"仅列出本机 Codex CLI 目录中的模型。PI 和独立核验使用最高可选推理档位，上限 Max。")+
  (role&&!p?para(tasks[role]):"")+list.map(profileForm).join("")+
  actions(p&&role&&p.stage!=="done"?btn("mention:"+role,"提及 "+teamName(role),"btn","at"):"",primary(p||!S.info.ready?"close":"saveModels",p||!S.info.ready?"完成":"保存分工")))
}
function editBrief(){
 if(p.stage==="writing")return popup("等待 PI 拟稿",details("原始课题",p.topic)+para(p.scope)+info("收到回复后即可核对并编辑任务书。"))
 if(p.stage!=="draft")return popup("研究任务书",para(p.brief)+actions(primary("close","完成")))
 popup("核对并锁定任务书",
   info("请补齐 PI 标注的待确认事项，可直接修改下方草案。锁定后将自动进行 7 次 Codex 发言，最后停在方案审核。")+
   field("editable","总任务书","确认研究边界",13,6000,p.brief)+
   actions(btn("end","结束讨论","btn danger"),btn("close","返回"),primary("lock","锁定并开始讨论","lock")))
}
function showMain(mode){
 retain();closeModal();pageMode=mode
 render(S,true);$("main").scrollTop=0
}
async function handle(action){
 const [a,key]=action.split(":")
 if(exited||busy)return
 if(a==="menu")return document.body.classList.toggle("opened")
 document.body.classList.remove("opened")
 switch(a){
 case "close":return closeModal()
 case "auth":access=read("key");closeModal();return syncRoom(selected,true)
 case "new":
    if(!p)return $("topic")?.focus()
    return syncRoom("",true)
 case "switch":return syncRoom(key,true)
 case "settings":return settingsPanel()
 case "models":return configure()
 case "member":return configure(key)
 case "saveModels":
    for(const r of everyone){
      if($("model-"+r))teamSetup[r]={model:read("model-"+r),effort:read("effort-"+r)}
    }
    closeModal();renderNav();renderInspector();notify("分工已更新。");return
 case "check":return act("check")
 case "create":
    if(!read("topic")){$("topic").focus();return notify("请先写下想讨论的课题。")}
    return act("create",{topic:read("topic"),scope:read("scope"),team:teamSetup})
 case "pause":return act("pause")
 case "resume":return act("resume")
 case "say":
    if(read("message"))return act("say",{text:read("message")})
    return $("message").focus()
 case "mention":
    if(!key)return popup("提及成员",[...everyone,"all"].map(r=>btn("mention:"+r,r==="all"?"@all · 所有成员":avatar(r,"sm")+teamName(r)+" · "+roles[r][1],"listRow")).join(""))
    showMain("chat")
    $("message").value+="@"+(key==="all"?"all":teamName(key))+" "
    return $("message").focus()
 case "brief":return editBrief()
 case "lock":return act("lock",{brief:read("editable")})
 case "chat":return showMain("chat")
 case "review":return showMain("review")
 case "revise":return popup("退回第 "+p.round+" 轮方案",
   info("锁定的任务书和上一轮异议会保留。团队将按你的意见重新讨论并投票，预计 7 次调用。")+
   field("note","需要改进什么？","说明疑点和期望的修正。",4,2000)+actions(btn("close","取消"),primary("submitRevision","重新讨论")))
 case "submitRevision":return act("revise",{text:read("note")})
 case "confirm":return popup("确认采纳第 "+p.round+" 轮方案",info("只记录采纳决定，不授权或启动任何实验。")+
   para(p.proposal)+reviewers.filter(r=>p.votes[r]?.stance==="保留意见").map(r=>info(teamName(r)+" 保留意见 · "+p.votes[r].text,true)).join("")+
   actions(btn("close","返回"),primary("approve","确认采纳","ok")))
 case "approve":return act("approve")
 case "end":return popup("结束本课题",info("本轮不会采纳方案。讨论保留在本次工作台内存中。",true)+actions(btn("close","返回"),primary("finish","确认结束")))
 case "finish":return act("end")
 case "exit":return popup("清空内存并退出",info("会停止所有运行中的发言，释放本服务内全部课题和旧版示例的内存。关闭后无法恢复。",true)+actions(btn("close","取消"),primary("shutdown","确认退出")))
 case "shutdown":return act("shutdown")
 }
}
function goodbye(){
 exited=true;clearInterval(timer);roomChannel?.close();closeModal();access="";p=null;S=null;promptDraft={}
 Object.keys(unsent).forEach(k=>delete unsent[k])
 document.body.innerHTML='<div class="goodbye"><h1>工作台已关闭</h1><p>本次内存会话已结束。</p></div>'
}
document.addEventListener("click",e=>{
 const el=e.target.closest("[data-act]")
 if(el)handle(el.dataset.act).catch(err=>notify(err.message))
})
document.addEventListener("change",e=>{
 if(!e.target.id.startsWith("model-"))return
 const r=e.target.id.slice(6),out=$("effort-"+r),levels=S.info.models[e.target.value]
 const value=out.disabled||!levels.includes(out.value)?levels.at(-1):out.value
 out.replaceChildren(...levels.map(x=>new Option(effortLabel(x),x,false,x===value)))
})
document.addEventListener("keydown",e=>{
 if(e.key==="Escape")document.body.classList.remove("opened")
 if(e.isComposing||e.key!=="Enter"||e.shiftKey)return
 if(e.target.id==="message"||e.target.id==="key"){
    e.preventDefault();handle(e.target.id==="key"?"auth":"say").catch(err=>notify(err.message))
 }
})
$("dialog").addEventListener("cancel",e=>{e.preventDefault();closeModal()})
window.addEventListener("pageshow",e=>{if(e.persisted)location.reload()})
document.addEventListener("visibilitychange",()=>{if(!document.hidden)syncRoom()})
const timer=setInterval(()=>{if(!document.hidden)syncRoom()},1300)
syncRoom()
