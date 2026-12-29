"use strict";
const nodeName=r=>p.nodes[r]==="hub"?"研究服务器":"个人电脑"
const preference=r=>p.preferences[r].model+" · "+p.preferences[r].effort
const val=id=>$(id).value.trim()
const lineItem=(name,description)=>`<span class="grow"><b>${esc(name)}</b><small>${esc(description)}</small></span>`
const version=()=>p.version?"v1."+(p.version-1):"草案"
const round=()=>"R"+String(p.draft).padStart(2,"0")
const isLab=()=>p.brief.kind==="lab"
const targetText=()=>isLab()?"验证集 RMSE ≤ "+p.brief.target:p.brief.target
const notice=(text,gold=false)=>`<div class="note${gold?" gold":""}">${esc(text)}</div>`
const actions=(...items)=>'<div class="actions">'+items.join("")+'</div>'
const primary=(id,text,n="")=>btn(id,text,"primary",n)
const chooser=(id,title,options,v)=>`<label class="field">${esc(title)}<select id="${id}" autocomplete="off">${options.map(([key,text])=>`<option value="${esc(key)}" ${key===v?"selected":""}>${esc(text)}</option>`).join("")}</select></label>`
function field(id,label,v="",type="text",hint="",placeholder=""){
 const attrs=`id="${id}" autocomplete="off" spellcheck="false" placeholder="${esc(placeholder)}" maxlength="${id==="title"?50:id==="model"?64:["opinion","report"].includes(id)?3000:800}"`
 const control=type==="area"?`<textarea ${attrs} rows="3">${esc(v)}</textarea>`:
   `<input ${attrs} type="${type}" value="${esc(v)}" ${type==="number"?'step="any" inputmode="decimal"':""}>`
 return `<label class="field">${esc(label)}${control}${hint?`<small>${esc(hint)}</small>`:""}</label>`
}
function show(title,body){
 const dialog=$("dialog")
 modalProject=p?.id
 seenTicket=p?{ticket:p.ticket,seq:p.seq}:null
 dialog.innerHTML=`<div class="dialogHead spread"><h2 id="dialogTitle">${esc(title)}</h2>${mini("close","close","关闭")}</div>
  <div class="dialogBody">${body}<div id="warning" class="alert" role="alert"></div></div>`
 if(!dialog.open)dialog.showModal()
 dialog.scrollTop=0
}
function closeModal(){
 const d=$("dialog")
 if(d.open)d.close()
 d.replaceChildren()
 seenTicket=null;modalProject=null
 newDraft={}
}
function go(v,tobottom=false){
 if(!pages[v])return
 closeModal()
 if($("message"))draftText[p.id]=$("message").value
 view=v
 $("main").scrollTop=0
 side();topbar();right();page()
 if(tobottom&&$("thread"))$("thread").scrollTop=$("thread").scrollHeight
}
function page(){
 if(view==="chat"){
   $("main").innerHTML=chat()
   $("thread").innerHTML=thread()
   return
 }
 const content={brief:briefPage,runs:runsPage,review:reviewPage,memory:memoryPage}
 const title=pages[view][1]
 $("main").innerHTML=`<section class="panel"><div class="spread"><div class="line">${btn("go:chat","‹ 讨论","mobile backChat")}<h1>${title}</h1></div>${tag(stage(),stat(p.stage)?"gold":"dim")}</div>
  <div class="subtitle"><span class="truncate">${esc(p.brief.topic)}</span> · ${version()}</div>
  ${p.paused?'<div class="pauseBanner line"><span class="grow">已暂停，新任务暂不执行。</span>'+primary("pause","继续协作","play")+'</div>':""}
  ${content[view]()}</section>`
}
function briefPage(){
 const b=p.brief
 return `<div class="box"><div class="spread"><h3>${p.version?"已锁定范围":"核对后锁定任务书"}</h3>${tag(version())}</div>
 ${item("研究目标",b.topic)}${item("已有方法",b.method)}${item("研究边界",b.scope)}${item("数据来源",p.source)}
 ${item("对照基线",b.baseline)}${item("目标指标",targetText())}${item("停止条件",b.stop)}</div>
 <h2>团队分工</h2><div class="box">
 <p class="fine muted">${p.version?"分工已锁定。":"点击成员可调整分工。"}模型为计划偏好，本地体验不会发起调用。</p>
 ${everyone.map(r=>btn("person:"+r,avatar(r,"sm")+lineItem(roles[r][0]+" · "+roles[r][1],nodeName(r)+" · 模拟　/　"+preference(r))+dot(online(r))+icon("right",14),"listRow")).join("")}</div>
 ${p.approved?notice("补充批准 v1.1 · "+round()+" · "+p.approved.idea+(p.approved.alpha?"，系数 "+p.approved.alpha:"")+"。只覆盖本次实验。"):
 notice(p.version?"目标与边界已锁定。修订实验提案不会改动原任务书。":"锁定后只开始评审。新实验仍需你单独批准。")}
 ${p.version?actions(btn("go:chat","返回讨论"),primary("go:review","查看审批","check")):
 actions(btn("edit","编辑任务书"),primary("confirmLock","锁定任务书","lock"))}`
}
function results(){
 const a=p.base,b=p.result
 if(!a)return p.report?item("实验报告",p.report):notice(isLab()?"锁定任务书后计算基线。":"自定义课题由你录入外部实验记录，工作台不会执行外部命令。")
 const diff=b&&a.rmse>0?(1-b.rmse/a.rmse)*100:0
 const label=b?(diff>0?"降低 ":diff<0?"增加 ":"无变化")+(diff?Math.abs(diff).toFixed(1)+"%":""):"基线"
 return `<div class="box resultBox"><div class="spread"><h3>验证集 RMSE</h3>${tag(label,diff<0?"gold":"")}</div>
 <div class="line resultNumber">${b?`<span class="muted">${num(a.rmse)}</span>${icon("arrow",22)}`:""}${num((b||a).rmse)}</div>
 <p class="fine muted">${esc(p.source)} · ${a.count} 条验证样本 · 目标 ≤ ${esc(p.brief.target)}</p>
 <div class="scrollTable"><table><thead><tr><th>区域</th><th>训练 / 验证</th><th>训练偏差</th><th>基线</th>${b?"<th>校准后</th>":""}</tr></thead><tbody>
 ${a.areas.map((r,i)=>`<tr><td>${esc(r.name)}</td><td>${r.train} / ${r.val}</td><td>${num(r.bias)}</td><td>${num(r.rmse)}</td>
 ${b?`<td class="${b.areas[i].rmse<=r.rmse?"green":"danger"}">${num(b.areas[i].rmse)}</td>`:""}</tr>`).join("")}
 </tbody></table></div>
 <p class="footnote">整体 RMSE 按全部验证样本计算。橙色标出误差上升的区域。</p></div>`
}
function progress(){
 const states=["draft","discuss","review","run","final","done"]
 const n=states.indexOf(({external:"discuss",report:"run",revise:"review"})[p.stage]||p.stage)
 return `<div class="progressSteps">${["任务书","评审","审批","实验","终审","结束"].map((text,i)=>
 `<span class="${i<n?"past":i===n?"here":""}">${text}</span>`).join("")}</div>`
}
function runsPage(){
 return progress()+(needsPeer()?notice(p.stage==="run"?"等待个人节点上的 Iris 复算结果。恢复上线后会自动继续。":"正在等待个人节点上的评审。",true)+actions(btn("settings","恢复节点")):"")+results()+(p.reason?notice(p.reason):"")+
 (isLab()?'<h2>计算方法</h2>'+notice("每个区域用训练集的「观测值 − 原预测值」求均值。每条验证预测加上该区域均值 × "+p.alpha+"，保持原模型和数据划分不变。"):"")+
 '<h2>执行时间线</h2><div class="box">'+(p.events.map(q=>`<div class="event"><small>${stamp(q.at)}</small><p>${esc(q.text)}</p></div>`).join("")||"尚未锁定任务书。")+'</div>'+
 actions(btn("go:chat","返回讨论"),view==="review"?primary("go:runs","实验明细"):primary("go:review","查看审批"))
}
function opinions(group=p.votes,showPending=true){
 return reviewers.map(r=>{
   const v=group[r]
   if(!v&&!showPending)return ""
   return `<div class="item">${avatar(r,"sm")}<div class="grow"><div class="line wrap"><b>${roles[r][0]}</b><small>${roles[r][1]}</small>
   ${v?tag(v.stance,v.stance==="支持"?"":"gold"):tag(online(r)?"待评审":"等待上线","dim")}</div>
   ${v?`<p class="descrip opinion">${esc(v.text)}</p>`:""}</div>
   ${!v&&p.stage==="external"&&online(r)?btn("vote:"+r,"提交意见"):""}</div>`
 }).join("")
}
function reviewPage(){
 const b=p.brief,st=p.stage
 if(st==="draft")return briefPage()
 if(st==="done"||st==="final")return progress()+notice(p.reason,p.verified===false)+results()+
   (st==="final"?actions(btn("end","结束，暂不采纳","btn danger"),p.verified===false?"":primary("accept","采纳本轮结果","ok")):
    actions(btn("go:memory","查看项目记忆"),primary("new","新建项目","plus")))
 if(st==="run")return runsPage()
 if(st==="report")return progress()+notice("已批准一次外部实验。请核对结果来源，此处只记录你提交的材料。")+
    item("授权方案",p.idea)+item("验收目标",targetText())+actions(primary("report","录入实验结果"))
 let tail=""
 if(!p.paused){
   if(st==="review")tail=actions(btn("end","驳回并结束","btn danger"),btn("revise","退回修改"),primary("confirmApprove","批准本次实验","ok"))
   if(st==="revise")tail=actions(btn("end","结束本轮","btn danger"),primary("revise","修改并重新评审"))
   if(st==="external")tail=actions(btn("end","结束本轮","btn danger"),btn("revise","修改提案"))
 }
 const offline=reviewers.some(r=>!online(r))
 return progress()+`<div class="box"><div class="spread"><h3>唯一提案 · ${round()}</h3>${tag(isLab()?"一次本地计算":"一次外部实验","blue")}</div>
   <p class="proposal">${esc(p.idea)}</p>
   ${isLab()?notice("按区域用训练残差均值校正预测，系数固定为 "+p.alpha+"。只比较校准前后误差，不重新训练模型。"):""}
   ${item("验收指标",targetText())}${item("边界",b.scope)}${p.remarks.length?item("修订说明",p.remarks.at(-1)):""}</div>
   <div class="spread"><h3>独立评审</h3><small>${Object.keys(p.votes).length} / 3 已提交</small></div>
   ${st==="external"?'<p class="explain">复制角色任务给你选择的评审者，再分别回填意见。三方提交后显示其他人的评审内容。</p>':""}
   <div class="box">${opinions()}</div>
   ${st==="revise"?notice("存在阻断项或支持不足，必须修订后再提交。",true):""}
   ${offline?notice("评审节点已离线。请在节点设置中模拟重新上线。",true)+actions(btn("settings","节点设置")):tail}`
}
function memoryPage(){
 const comments=p.messages.filter(m=>m.who==="me"&&!m.tag)
 return notice(S.server?"工作区记录由 Hub 保管。":"当前记录只在内存中，刷新页面可继续查看，退出服务后清空。")+
   '<h2>研究决定</h2><div class="box">'+item("当前状态",stage())+item("锁定目标",targetText())+
   (p.approved?item("已批准",p.approved.idea+(p.approved.alpha?" · 系数 "+p.approved.alpha:"")):"")+
   (p.reason?item("停止原因",p.reason):item("下一步",stateNames[p.stage]))+'</div>'+
   '<h2>方案与异议</h2><div class="box">'+item(round(),p.idea+(p.alpha?" · 系数 "+p.alpha:""))+
   (Object.keys(p.votes).length?opinions(p.votes,false):'<small>本轮暂无评审意见。</small>')+'</div>'+
   [...p.history].reverse().map(h=>`<details class="box"><summary>R${String(h.draft).padStart(2,"0")} · 已退回 ${esc(h.idea)} ${h.alpha?" · "+h.alpha:""}</summary>
    ${item("退回原因",p.remarks[h.draft-1])}${opinions(h.votes,false)}</details>`).join("")+
   '<h2>我的补充</h2><div class="box">'+(comments.map(c=>item(stamp(c.at),c.text)).join("")||'<small>在团队讨论中发言，会同步显示在这里。</small>')+'</div>'+
   actions(btn("go:runs","实验明细"),btn("go:chat","返回讨论"))
}

function projects(){
 show("切换项目",S.projects.map(q=>btn("switch:"+q.id,icon("grid",18)+lineItem(q.title,q.paused?"已暂停":stateNames[q.stage])+(q.id===p.id?icon("ok"):""),"listRow "+(q.id===p.id?"active":""))).join("")+
 actions(primary("new","新建项目","plus")))
}
function person(r){
 const details={
  pi:"组织评审，检查目标、边界和停止条件，只提交一个提案。",
  dev:"读取各区数据，计算原预测的误差，在获批后执行一次校准。",
  critic:"检查训练样本和校准风险，保留独立的反对意见。",
  check:"复算验证集指标，核对停止条件，在结果待核验时阻止终审。"
 }
 const canAssign=!p.version&&["critic","check"].includes(r)
 const pref=p.preferences[r]
 const options=["可用最高档","Max",...(["pi","check"].includes(r)?[]:["Extra High","High","标准"])]
 show(roles[r][0]+" · "+roles[r][1],
   '<div class="line">'+avatar(r,"big")+lineItem(nodeName(r)+" · 模拟节点",online(r)?"当前在线":"等待上线")+'</div><hr>'+
   notice(!isLab()&&r!=="pi"?"此角色等待人工回填独立意见，不会自动连接外部模型。":details[r])+
   item("运行方式",isLab()?"本地程序与规则":"任务卡与人工评审")+
   (p.votes[r]?item("本轮意见",p.votes[r].text):"")+
   (p.version?item("模型偏好",preference(r))+'<p class="explain">这是锁定的计划配置，没有实际调用模型。</p>':
     field("model","计划使用的模型",pref.model,"text","只记录偏好，最多 64 字。不会连接账号或消耗额度。")+
     chooser("effort","推理档位",options.map(name=>[name,name]),pref.effort))+
   (canAssign?chooser("node","分配节点",[["hub","研究服务器"],["peer","个人电脑"]],p.nodes[r]):"")+
   actions(btn("mentionOne:"+r,"在讨论中提及","btn","at"),!p.version?primary("place:"+r,"保存分工"):""))
}
function settings(){
 show("节点与设置",
   notice("体验版在本机用规则和统计程序协作。两个模拟节点共用当前进程，不连接学校、订阅模型或外部存储。")+
   '<h3 class="rowTitle">模拟节点</h3>'+nodes()+
   '<p class="explain">模拟个人电脑离线后，分配在这里的评审将等待重新上线。其余步骤可以继续。</p>'+
   btn("peer:"+(p.online?"off":"on"),p.online?"模拟个人电脑离线":"恢复上线并同步","btn block","monitor")+
   '<hr><h3>本机命令检测</h3><p class="explain">只检查命令是否在 PATH 中，未读取账号或登录凭据。</p>'+
   [["codex","Codex CLI"],["claude","Claude Code"],["agy","Antigravity CLI"],["gemini","Gemini CLI"]].map(([k,name])=>
   `<div class="spread tool"><span>${name}</span>${tag(S.tools[k]?"已发现 · 未启用":"未发现","dim")}</div>`).join("")+
   '<hr><h3>数据保留</h3><p class="descrip">只在服务内存中保留项目。关闭网页不影响进度，退出服务会清空所有项目。</p>'+
   actions(btn("stop","清空内存并退出","btn danger"),primary("close","完成")))
}
function newProject(){
 newDraft={}
 show("新建项目",
  '<p class="descrip">选择一种体验方式，所有项目仅在本次服务运行期间保留。</p><div class="types">'+
  [["lab","lab","区域校准实验","使用合成数据或导入 CSV，实际计算误差和校准结果。"],
   ["manual","book","自定义研究课题","分步明确目标和边界，分发评审任务，手动回填意见与结果。"],
   ["sample","play","快速体验审批","从已经完成三方评审的示例开始，直接查看异议和实验。"]]
  .map(([key,symbol,title,desc])=>btn("type:"+key,`<span class="typeIcon">${icon(symbol,21)}</span>${lineItem(title,desc)}${icon("right",14)}`,"listRow type")).join("")+'</div>')
}
let editTicket
function startDraft(kind,edit=false){
 const b=p.brief
 newDraft=edit?{...b,idea:p.idea,alpha:p.alpha,edit:true}:kind==="lab"?
  {kind,title:"区域校准实验 "+(S.projects.length+1),topic:"降低各区域的预测误差",method:"现有模型已给出预测值。检查训练残差能否校准验证集。",target:"0.32",alpha:"0.75"}:{kind}
 editTicket={id:p.id,seq:p.seq,ticket:p.ticket}
 wizard(1)
}
function wizard(step){
 const d=newDraft,lab=d.kind==="lab"
 const prompt=(id,name,example="",type="text",hint="")=>field(id,name,d[id]??"",type,hint,example)
 const title=["研究意图","实验边界","确认草案"][step-1]
 let html=`<div class="spread"><span class="green">第 ${step} 步，共 3 步</span><small>${lab?"区域校准实验":"自定义课题"}</small></div>
  <div class="steps">${[1,2,3].map(i=>`<span class="${i<step?"past":i===step?"here":""}"></span>`).join("")}</div>`
 if(step===1){
   html+=prompt("title","项目名称","例如，跨区域预测研究")+prompt("topic","想解决的具体问题","例如，让现有方法对未见区域更稳定","area")+
     prompt("method","目前的方法、已有结果或疑点","已有的模型、数据，以及遇到的困难","area")
 }else if(step===2&&lab){
   html+=notice("固定预测模型和 train / val 划分，只检验一种校准系数。基线达标或一次获批验证后停止。")+
     prompt("target","目标 RMSE 上限","","number","小于或等于这个数值即达到目标。")+
     prompt("alpha","初始校准系数","","number","0.01 至 1，批准前可退回修改。")+
     '<label class="field">可选数据文件<input type="file" id="csv" accept=".csv,text/csv" autocomplete="off"><small id="fileNote">'+
     esc(d.filename||(d.edit&&p.source==="导入 CSV"?"沿用现有数据":"留空使用内置合成数据。"))+
     '</small></label>'+btn("clearFile","撤销文件选择","fine green")+
     '<details class="fileHelp"><summary>CSV 格式与示例</summary><p>UTF-8，最多 4,000 行。2 至 10 个区域，每个区域的 train、val 至少各两条。仅在内存中处理。</p>'+
     '<pre>region,split,observed,predicted\nA,train,8,7\nA,train,6,5\nA,val,8,7\nA,val,7,6\nB,train,7,8\nB,train,8,9\nB,val,4,5\nB,val,6,7</pre></details>'
 }else if(step===2){
   html+=prompt("scope","允许调整什么？禁止改变什么？","例如，固定模型和数据，仅改损失函数","area")+
    prompt("baseline","现有基线和对照条件","基线、来源、数据划分和现有指标")+
    prompt("target","验收指标与阈值","例如，验证集 MAE 降低 5%")+
    prompt("stop","停止条件","例如，达标或完成一次验证即停止")+
    prompt("idea","提交独立评审的一个实验方案","记录具体改动、对照、风险及复核方法","area")
 }else{
   html+=notice("创建后可继续编辑草案。任务书锁定、实验批准分别由你确认。")+
    item("项目",d.title)+item("目标",d.topic)+item("现状",d.method)+
    (lab?item("数据",d.filename||(d.edit?p.source:"内置合成数据"))+item("实验","校准系数 "+d.alpha+"，验证目标 RMSE ≤ "+d.target+"，最多一次。"):
     item("范围",d.scope)+item("基线",d.baseline)+item("指标",d.target)+item("停止条件",d.stop)+item("提案",d.idea))
 }
 const back=step===1?(d.edit?"close":"new"):"back:"+(step-1)
 show((d.edit?"编辑":"新建")+" · "+title,html+actions(btn(back,step===1&&d.edit?"取消":"上一步"),
    step===3?primary("saveDraft",d.edit?"保存修改":"创建项目","ok"):primary("next:"+step,"下一步","arrow")))
 if(d.edit)seenTicket=editTicket
}
async function nextDraft(step,back=false){
 const d=newDraft
 for(const input of $("dialog").querySelectorAll("input:not([type=file]),textarea")){
   if(!back&&!input.value.trim()){input.focus();return notify("请先填写"+input.parentElement.firstChild.textContent+"。")}
   d[input.id]=input.value.trim()
 }
 if($("csv")?.files.length){
   const f=$("csv").files[0]
   if(f.size>240000)return notify("CSV 需小于 240 KB。")
   const csv=await f.text()
   if(!csv.trim())return notify("不能使用空 CSV。")
   d.csv=csv;d.filename=f.name
 }
 if(!back&&step===2&&d.kind==="lab"&&(+d.target<0||+d.target>1e7||+d.alpha<.01||+d.alpha>1))return notify("请检查目标值与系数范围。")
 wizard(back?step:step+1)
}
function revise(){
 const a=p.alpha>.6?"0.6":"0.5"
 show("修订 "+round()+" 并重新评审",
   notice("本轮提案与意见将保留在项目记忆中。必须收齐新意见并重新批准，才能实验。")+
   (isLab()?field("alpha","新的校准系数",p.alpha===.5?"0.6":a,"number","当前为 "+p.alpha+"，取值 0.01 至 1。"):
     field("idea","修订后的唯一方案",p.idea,"area"))+
   field("remarks","修订原因",isLab()&&p.alpha>.6?"采纳方法评审的建议，降低过度校正风险。":"","area","","说明本次修改依据与限制")+
   actions(btn("close","取消"),primary("submitRevise","提交重新评审")))
}
function voteDialog(r){
 const packet=p.packets[r]
 show(roles[r][0]+" · 回填"+roles[r][1]+"意见",
   item("计划模型",preference(r))+
   '<p class="explain">复制以下任务给对应的评审者，回填独立意见。本应用不自动外发内容。</p>'+
   `<textarea class="packet" id="packet" rows="6" readonly autocomplete="off">${esc(packet)}</textarea>`+
   btn("copy","复制任务","btn","copy")+
   chooser("stance","评审立场",[["","请选择"],["支持","支持"],["保留意见","保留意见"],["阻断","阻断 · 必须修订"]],"")+
   field("opinion","依据与理由","","area","","请记录证据、风险、局限或需要修改的地方。")+
   actions(btn("close","取消"),primary("submitVote:"+r,"提交独立意见")))
}
function confirmApprove(){
 const caution=Object.values(p.votes).filter(v=>v.stance!=="支持").map(v=>v.text)
 show("确认批准 "+round(),
  notice(isLab()?"仅在内存中运行一次固定系数校准。不会调用外部模型。":"只登记一次外部实验授权。需要你在外部执行并回填结果。")+
  item("方案",p.idea)+(isLab()?item("固定系数",p.alpha):"")+item("目标",targetText())+item("范围",p.brief.scope)+
  (caution.length?notice("保留意见 · "+caution.join(" / "),true):"")+
  actions(btn("close","再看看"),primary("approve",isLab()?"批准并运行一次":"确认一次授权","ok")))
}
function openDecision(){
 if(p.paused)return go("review")
 const next={draft:"brief",run:"runs",done:"memory"}
 go(next[p.stage]||"review")
}
function mention(){
 show("提及成员",everyone.map(r=>btn("mentionOne:"+r,avatar(r,"sm")+lineItem(roles[r][0],roles[r][1])+dot(online(r)),"listRow")).join("")+btn("mentionOne:all","@all　全体成员","listRow"))
}
function writeMessage(str){
 closeModal()
 if(view!=="chat")go("chat",true)
 const input=$("message")
 input.value=(input.value.replace(/@$/,"")+str).slice(0,3000)
 input.focus()
}
const shortcuts={"/logs":["runs","实验记录"],"/history":["memory","项目记忆"],"/brief":["brief","研究任务书"],"/review":["review","审批中心"],"/usage":["settings","节点与设置"],"/pause":["pause","暂停协作"],"/resume":["resume","继续协作"]}
function commands(){
 show("快捷指令",Object.entries(shortcuts).map(([k,[,n]])=>btn("cmd:"+k,"<b>"+k+"</b><span class='muted'>"+n+"</span>","listRow")).join(""))
}
async function send(){
 const box=$("message"),text=box.value.trim()
 if(!text)return box.focus()
 if(text==="@")return mention()
 if(text==="/")return commands()
 if(text.startsWith("/")){
   if(!Object.hasOwn(shortcuts,text))return notify("暂不支持这条指令，点击 / 查看快捷指令。")
   box.value=""
   return execute("cmd:"+text)
 }
 if(await change("say",{text}))$("message")?.focus()
}
async function execute(code){
 const [a,key]=code.split(":")
 if(busy)return
 if(a==="menu")return document.body.classList.toggle("opened")
 document.body.classList.remove("opened")
 switch(a){
 case "go":return go(key)
 case "close":return closeModal()
 case "unlock":access=val("pass");closeModal();return refresh(null,true)
 case "projects":return projects()
 case "switch":{
   const next=await api("/state?id="+key)
   closeModal();accept(next);return go("chat")
 }
 case "person":return person(key)
 case "decision":return openDecision()
 case "settings":return settings()
 case "place":return change("place",{role:key,node:$("node")?val("node"):p.nodes[key],model:val("model"),effort:val("effort")})
 case "peer":
   if(await change("peer",{online:key==="on"}))notify(p.online?"个人节点已重新上线。":"个人节点已离线。")
   return
 case "pause":
   if(await change("pause",{paused:!p.paused}))notify(p.paused?"已暂停，进度保留在内存中。":"已恢复协作。")
   return
 case "new":return newProject()
 case "edit":return startDraft(p.brief.kind,true)
 case "type":return key==="sample"?change("sample"):startDraft(key)
 case "next":return nextDraft(Number(key))
 case "back":return nextDraft(Number(key),true)
 case "clearFile":
   $("csv").value=""
   delete newDraft.csv;delete newDraft.filename
   $("fileNote").textContent=newDraft.edit?"沿用原数据":"留空使用内置合成数据。"
   return
 case "saveDraft":
   if(await change(newDraft.edit?"edit":"create",newDraft)){
      newDraft={};go("brief")
   }
   return
 case "confirmLock":
   return show("锁定总任务书 v1.0",item("课题",p.brief.topic)+item("范围",p.brief.scope)+item("停止条件",p.brief.stop)+
     notice("锁定后，项目将按这个范围进入独立评审。此操作不批准实验。")+
     actions(btn("close","返回检查"),primary("lock","确认锁定","lock")))
 case "lock":
   if(await change("lock"))go(isLab()?"chat":"review",true)
   return
 case "vote":return voteDialog(key)
 case "submitVote":return change("vote",{role:key,stance:val("stance"),text:val("opinion")})
 case "copy":
   try{await navigator.clipboard.writeText($("packet").value);notify("任务已复制。")}
   catch{$("packet").select();notify("已选中，请按 Ctrl+C 复制任务。")}
   return
 case "confirmApprove":return confirmApprove()
 case "approve":
   if(await change("approve"))go(isLab()?"chat":"review",true)
   return
 case "revise":return revise()
 case "submitRevise":
   if(await change("revise",{text:val("remarks"),...(isLab()?{alpha:val("alpha")}:{idea:val("idea")})}))go(isLab()?"chat":"review",true)
   return
 case "report":return show("录入外部结果",field("report","数据来源、实际结果与局限","","area","这里不会对外部实验做自动核验。")+actions(btn("close","返回"),primary("submitReport","提交终审")))
 case "submitReport":return change("report",{text:val("report")})
 case "end":
 case "accept":{
   const accept=a==="accept"
   return show(accept?"确认采纳成果":"确认结束本轮",notice(accept?"采纳当前版本并结束本轮研究。":"本项目将停止推进，已有记录仍可查看。",!accept)+
     actions(btn("close","返回"),primary("finish:"+(accept?"yes":"no"),accept?"确认采纳":"确认结束")))
 }
 case "finish":if(await change("finish",{accept:key==="yes"}))go("memory");return
 case "mention":return mention()
 case "mentionOne":return writeMessage("@"+(key==="all"?"all":roles[key][0])+" ")
 case "quote":return writeMessage("「"+p.messages[Number(key)].text.slice(0,150)+"」\n")
 case "commands":return commands()
 case "cmd":{
   closeModal()
   const v=shortcuts[key][0]
   if(v==="settings")return settings()
   if(v==="pause"||v==="resume"){
     if(p.paused===(v==="pause"))return notify("已处于该状态。")
     return execute("pause")
   }
   return go(v)
 }
 case "send":return send()
 case "stop":return show("清空内存并退出",notice("所有打开的项目、讨论和审批进度将随服务结束而消失。此操作无法恢复。",true)+
    actions(btn("close","取消"),primary("shutdown","确认退出")))
 case "shutdown":
   await api("/action",{action:"shutdown",id:modalProject,ticket:seenTicket.ticket,seq:seenTicket.seq})
   sessions?.postMessage("exit")
   return disconnected()
 }
}
function disconnected(){
 clearInterval(poll)
 sessions?.close()
 clearTimeout(toastTimer)
 closeModal()
 access="";S=p=null;newDraft={}
 for(const id of Object.keys(draftText))delete draftText[id]
 document.body.innerHTML='<div class="goodbye"><h1>体验已结束</h1><p>本次会话已清空。重新启动 BeagleAgent 后可再次体验。</p></div>'
}
document.addEventListener("click",event=>{
 const control=event.target.closest("[data-act]")
 if(control)execute(control.dataset.act).catch(err=>notify(err.message))
})
document.addEventListener("keydown",event=>{
 if(event.key==="Escape")document.body.classList.remove("opened")
 if(event.isComposing||event.key!=="Enter"||event.shiftKey)return
 if(event.target.id==="pass"){event.preventDefault();execute("unlock");return}
 if(event.target.id==="message"){event.preventDefault();execute("send").catch(err=>notify(err.message))}
})
$("dialog").addEventListener("cancel",event=>{event.preventDefault();closeModal()})
$("dialog").addEventListener("click",event=>{
 const d=$("dialog")
 if(event.target!==d)return
 const rect=d.getBoundingClientRect()
 if(event.clientX<rect.left||event.clientX>rect.right||event.clientY<rect.top||event.clientY>rect.bottom)closeModal()
})
const sessions=typeof BroadcastChannel==="function"?new BroadcastChannel("beagle-local-session"):null
if(sessions)sessions.onmessage=event=>{if(event.data==="exit"&&$("shell"))disconnected()}
const poll=setInterval(()=>{if(!document.hidden)refresh()},1100)
document.addEventListener("visibilitychange",()=>{if(!document.hidden&&$("shell"))refresh()})
window.addEventListener("pageshow",event=>{if(event.persisted)location.reload()})
refresh()
