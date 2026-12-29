"use strict"
// No persistent state except the revocable HttpOnly pairing cookie.
const $=id=>document.getElementById(id)
const esc=v=>String(v??"").replaceAll("&","&amp;").replaceAll("<","&lt;").replaceAll(">","&gt;").replaceAll('"',"&quot;").replaceAll("'","&#39;")
const button=(action,title,cls="",attr="")=>'<button class="'+cls+'" data-action="'+action+'" '+attr+'>'+esc(title)+'</button>'
const stamp=(t,date=false)=>t?new Date(t*1000).toLocaleString("zh-CN",{hour:"2-digit",minute:"2-digit",...(date?{month:"numeric",day:"numeric"}:{})}):""
const states={chat:"自由发言",draft:"任务书待锁定",writing:"拟定任务书",discuss:"团队讨论",review:"方案待审核",revise:"分歧待处理",done:"已结束"}
const model=s=>String(s||"").replace(/^claude-/,"").replace(/^gemini-/,"Gemini ").replace(/^gpt-/,"GPT-").replace(/^ext:[a-f0-9]+:/,"")
const dataName=c=>c.server?"Server2":"Windows"
let view=null,tab="chat",timer,noticeTimer,serial=0,limit=80,busy=false,closed=false,pending=null,unconfirmed=null
let invite=location.hash.slice(1)
if(invite)history.replaceState(null,"",location.pathname)
function notice(t){
 clearTimeout(noticeTimer)
 $("feedback").textContent=t
 $("feedback").hidden=false
 noticeTimer=setTimeout(()=>$("feedback").hidden=true,5500)
}
function finish(msg){
 closed=true;clearTimeout(timer);serial++
 Shots.hide();Shots.clear("phone")
 if($("dialog").open)$("dialog").close()
 view=pending=unconfirmed=null
 $("app").hidden=true
 $("content").replaceChildren()
 $("draft").value=$("note").value=""
 $("title").textContent=$("mentions").textContent=$("progress").textContent=""
 $("gate").querySelector("p").textContent=msg
 $("gate").hidden=false
}
async function request(obj){
 const ctl=new AbortController(),end=setTimeout(()=>ctl.abort(),15000)
 try{
  const res=await fetch(location.pathname,{method:"POST",headers:{"X-Beagle-Mobile":"09","Content-Type":"application/json"},
                     body:JSON.stringify(obj),cache:"no-store",credentials:"same-origin",redirect:"error",signal:ctl.signal})
  if(res.status===403)throw Object.assign(new Error("配对已失效。请在电脑的原会话中重新扫码。"),{expired:true})
  if(res.status===409||res.status===400||res.status===413){
    const data=await res.json()
    throw Object.assign(new Error(data.error||"无法提交，请检查内容和当前进度。"),{rejected:true})
  }
  if(!res.ok)throw new Error()
  return await res.json()
 }finally{clearTimeout(end)}
}
function online(ok){
 $("network").textContent=ok?"Server2 在线 · "+view.members.length+" 位成员":"连接中断 · 正在重连"
 $("network").parentNode.classList.toggle("offline",!ok)
}
function schedule(){
 clearTimeout(timer)
 if(!closed)timer=setTimeout(poll,document.hidden?18000:view?.jobs.length?1800:3800)
}
async function poll(){
 if(busy||closed)return
 const id=++serial
 try{
  const payload=invite?{action:"pair",code:invite}:{action:"read",seen:view?.rev,limit}
  const response=await request(payload)
  if(id!==serial||closed)return
  invite=""
  if(!response.unchanged)render(response)
  online(true)
 }catch(e){
  if(id!==serial)return
  if(e.expired){
   if(invite){invite="";return poll()}
   return finish(e.message)
  }
  if(view)online(false)
  else $("gate").querySelector("p").textContent="无法连接 Server2，正在重试。若临时入口已重启，请重新扫码。"
 }finally{if(id===serial)schedule()}
}
function avatar(who,index){
 return '<span class="avatar a'+Math.max(0,index%4)+'">'+esc(Array.from(who||"·")[0].toUpperCase())+'</span>'
}
function message(m,i){
 const mine=m.role==="me",sys=m.role==="system",who=sys?"工作台":mine?"你":m.name
 const heading='<div class="by">'+(sys?"":avatar(who,view.members.findIndex(c=>c.role===m.role)))+
   '<b>'+esc(who)+'</b><small>'+esc(m.label)+'</small><time>'+stamp(m.at)+'</time></div>'
 const details=m.model?'<div class="meta">'+(m.actual_model?"回报 ":"请求 ")+esc(model(m.actual_model||m.model))+
    ' · '+(m.actual_effort?"":"请求 ")+esc(m.actual_effort||m.effort)+'</div>':""
 return '<article class="'+(sys?"system":mine?"message mine":"message")+'">'+heading+'<div class="body">'+esc(m.text)+'</div>'+Shots.message(m,view.total-view.messages.length+i)+details+'</article>'
}
function members(){
 return '<p class="info">订阅剩余额度按登录账号共享。不同成员的百分比不能相加。时间为手机本地时间。</p>'+view.members.map((c,i)=>{
  const q=c.quota
  const windows=q.windows.map(w=>{
    const expired=w.reset&&w.reset*1000<=Date.now()
    const label=(["opus","sonnet"].includes(w.group)?w.group+" ":"")+(w.minutes===10080?"7 天":w.minutes&&w.minutes%60===0?w.minutes/60+" 小时":w.minutes?w.minutes+" 分钟":"本期")
    return '<div class="line"><small class="grow">'+esc(label)+(w.reset?" · "+stamp(w.reset,true)+" 重置":"")+'</small><strong class="'+(w.left<15||expired?"warn":"")+'">'+(expired?"待刷新":esc(w.left)+"%")+'</strong></div>'+
     (expired?"":'<meter min="0" max="100" low="15" optimum="100" value="'+Number(w.left)+'"></meter>')
  }).join("")
  return '<article class="card"><div class="by">'+avatar(c.name,i)+'<b>'+esc(c.name)+'</b><small>'+esc(c.job)+'</small><i class="'+(c.online?"":"away")+'"></i>'+esc(c.online?"在线":"离线")+'</div><div class="info">'+
   dataName(c)+" · "+esc(model(c.model))+" · "+esc(c.effort)+'</div>'+(windows||'<p class="muted">'+(c.online?"CLI 暂未返回额度":"等待设备上线")+'</p>')+
   '<div class="meta">'+(q.shared?"共享自 Server2 · Codex":"同账号共享")+(q.checked?" · "+stamp(q.checked)+" 查询":"")+'</div></article>'
 }).join("")
}
function review(){
 const card=(title,text)=>text?'<div class="card"><h3>'+esc(title)+'</h3><div class="body">'+esc(text)+'</div></div>':""
 const p=view
 let html='<p class="info">R'+p.round+" · "+esc(states[p.stage])+" · 版本 "+p.seq+"</p>"
 html+=card("原始目标",p.topic)+card("研究边界",p.scope)+card("总任务书",p.brief)+card("本轮方案",p.proposal)
 for(const [id,vote] of Object.entries(p.votes||{})){
  const c=p.members.find(x=>x.role===id)
  html+=card((c?.name||"评审")+" · "+vote.stance,vote.text)
 }
 if(p.decision)html+=card("处理结果",p.decision)
 if(p.paused||p.jobs.length)return html+'<p class="info">请回到讨论查看任务进度。成员回应完成后可审核。</p>'
 if(["draft","review","revise"].includes(p.stage)){
  html+='<p class="info">锁定或退回会继续讨论。采纳只记录本轮决定，不启动实验。</p><div class="choices">'+button("end","结束课题","danger")+
  (p.stage==="draft"?button("lock","锁定任务书","primary"):button("revise","退回修订")+(p.stage==="review"?button("approve","采纳方案","primary"):""))+'</div>'
 }
 return html
}
function render(next,changed=false){
 const prev=view,first=!prev
 view=next
 const p=view,feed=$("feed"),wasEnd=feed.scrollHeight-feed.scrollTop-feed.clientHeight<80
 const top=feed.scrollTop,oldHeight=feed.scrollHeight
 $("gate").hidden=true;$("app").hidden=false
 $("title").textContent=p.title
 $("people").textContent="成员与额度"
 $("review").hidden=p.kind!=="research"
 $("review").classList.toggle("pending",["draft","review","revise"].includes(p.stage)&&!p.jobs.length)
 document.querySelectorAll("nav button").forEach(b=>b.classList.toggle("on",b.dataset.key===tab))
 $("footer").hidden=tab!=="chat"||p.stage==="done"
 $("composer").hidden=p.paused
 $("draft").maxLength=p.kind==="research"?2000:6000
 const running=!!p.jobs.length,plain=p.stage==="chat"
 const waiting=p.jobs.filter(j=>!j.running).some(j=>!p.members.find(c=>c.role===j.role)?.server)&&!p.desktop
 const active=p.jobs.filter(j=>j.running).map(j=>p.members.find(c=>c.role===j.role)?.name).join("、")
 const status=p.paused?(p.blocked?"成员不可用，请在电脑核对":"讨论已暂停"):waiting&&!active?"等待 Windows 上线":
   Shots.progress(p,p.members.length)||(active?active+" 正在回应":running?"任务已排队":p.kind==="research"?states[p.stage]:"")
 $("progress").innerHTML=(status?'<div class="grow">'+esc(status)+(p.waiting?" · 待发 "+p.waiting:"")+'</div>':"")+
   (p.paused?button("resume","继续讨论"):running?button("pause","暂停"):"")+
   (plain&&running?button("stop_turn","停止本轮","danger"):"")
 $("correct").hidden=!plain||!running
 $("send").textContent=running?"排队发送":"发送 ↑"
 $("hint").textContent=running?"保留已发言":"发到原群聊"
 $("mentions").innerHTML=p.mode==="blind"?"":p.members.map((c,i)=>button("mention","@"+c.name,"",'data-key="'+i+'"')).join("")
 const head=p.total>p.messages.length?(limit<400?button("more","查看更早消息"):'<div class="muted">手机显示最近 400 条</div>'):""
 const alert=!p.desktop&&p.members.some(c=>!c.server)?'<p class="info">Windows 离线。本机成员会等待重连。'+(p.mode==="blind"?"":"可 @ 在线的 Server2 成员继续讨论。")+'</p>':""
 $("content").innerHTML=tab==="members"?members():tab==="review"?review():head+alert+p.messages.map(message).join("")+
   (!p.messages.length?'<p class="info">已连接原会话。发言会同步到电脑端。</p>':"")
 if(tab!=="chat"){feed.scrollTop=changed?0:top;$("latest").hidden=true}
 else if(first||changed||wasEnd){feed.scrollTop=feed.scrollHeight;$("latest").hidden=true}
 else {
  feed.scrollTop=p.messages.length>prev.messages.length&&p.total===prev.total?top+feed.scrollHeight-oldHeight:top
  if(p.total>prev.total)$("latest").hidden=false
 }
 online(true)
}
function pack(action){
 const p=view
 return {action,seq:p.seq,version:p.version,nonce:Array.from(crypto.getRandomValues(new Uint8Array(16)),n=>n.toString(16).padStart(2,"0")).join("")}
}
async function send(data){
 if(closed||busy)return
 busy=true;serial++
 $("send").disabled=true
 if(unconfirmed&&data.action===unconfirmed.action&&data.version===unconfirmed.version&&data.text===unconfirmed.text&&data.images===unconfirmed.images)
   data=unconfirmed
 try{
   const response=await request(data)
   unconfirmed=null
   if(response.left)return finish("本设备已退出。重新进入需要再次配对。")
   if(["say","interrupt"].includes(data.action)&&$("draft").value.trim()===data.text)$("draft").value=""
   if(data.images)Shots.clear("phone",data.images)
   pending=null
   if($("dialog").open)$("dialog").close()
   render(response)
   if(data.action==="say"||data.action==="interrupt")$("feed").scrollTop=$("feed").scrollHeight
   else notice("操作已提交至原会话")
 }catch(e){
   if(e.expired)return finish(e.message)
   if($("dialog").open)$("dialog").close()
   unconfirmed=e.rejected?null:data
   notice(e.rejected?e.message:"网络中断，尚未确认结果。请先核对原会话。")
 }finally{
   busy=false;$("send").disabled=false;schedule()
 }
}
const questions={
 lock:["锁定本版任务书？","团队将在当前范围内继续讨论，使用已有订阅额度。","锁定并继续"],
 approve:["采纳本轮方案？","只记录你的决定，不启动任何实验。","确认采纳"],
 revise:["退回给团队修订？","请说明需要调整的地方，提交后将重新讨论。","退回修订"],
 end:["结束课题？","将关闭当前课题，不采纳本轮方案。","结束课题"],
 details:["当前设备","仅能访问所配对的一个会话。可收藏此页面。退出后撤销本设备，其他成员继续工作。","退出此设备"],
 interrupt:["打断并发送？","已发言保留，当前任务及排队中的消息会被取消。","打断并发送"]
}
document.addEventListener("click",e=>{
 const b=e.target.closest("button")
 if(!b||busy||!view)return
 const a=b.dataset.action
 if(!a)return
 if(a==="tab"){tab=b.dataset.key;render(view,true);return}
 if(a==="latest"){$("feed").scrollTop=$("feed").scrollHeight;$("latest").hidden=true;return}
 if(a==="more"){limit+=80;poll();return}
 if(a==="mention"){$("draft").value+="@"+view.members[Number(b.dataset.key)].name+" ";$("draft").focus();return}
 if(a==="cancel"){pending=null;$("dialog").close();return}
 if(a==="confirm"){
   if(pending.action==="revise"){
    pending.text=$("note").value.trim()
    if(!pending.text){$("note").focus();return}
   }
   send(pending);return
 }
 const data=pack(a)
 if(a==="interrupt"||a==="say"){
   data.text=$("draft").value.trim()
   const extra=Shots.payload("phone")
   if(!extra)return
   Object.assign(data,extra)
   if(!data.text&&!data.images){$("draft").focus();return}
 }
 if(questions[a]){
  const [title,body,ok]=questions[a]
  $("question").textContent=title;$("explain").textContent=body;$("confirm").textContent=ok
  $("note").hidden=a!=="revise";$("note").value=""
  pending=a==="details"?{action:"leave"}:a==="interrupt"?data:{...data,confirm:true}
  $("dialog").showModal()
 }else send(data)
})
document.addEventListener("visibilitychange",()=>{if(!document.hidden)poll()})
window.addEventListener("pageshow",event=>{if(event.persisted)poll()})
window.addEventListener("online",poll)
Shots.init(notice,async (index,number)=>{
 try{return await request({action:"image",index,number})}
 catch(e){if(e.expired){finish(e.message);return null}throw e}
})
$("addImage").innerHTML=Shots.picker()
poll()
