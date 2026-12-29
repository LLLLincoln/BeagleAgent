"use strict"
// All attachment drafts are scoped to the current page and conversation pane.
window.Shots=(()=>{
 const drafts=new Map(),max=840000
 let warn,fetchImage,viewer,serial=0
 const wrap=e=>e.target.closest("[data-shots]")
 const active=k=>Array.from(document.querySelectorAll("[data-shots]")).filter(b=>b.dataset.shots===k)
 function init(notify,read){
   warn=notify;fetchImage=read
 }
 function hide(){
   serial++
   viewer?.close()
   viewer?.remove()
   viewer=null
 }
 function preview(url){
   if(!/^data:image\/(png|jpeg);base64,[A-Za-z0-9+/]+=*$/.test(url))return warn("截图无效")
   hide()
   const el=document.createElement("dialog"),img=new Image(),close=document.createElement("button")
   viewer=el;el.className="shotViewer";el.setAttribute("aria-label","截图预览")
   close.type="button";close.textContent="关闭";close.onclick=hide
   img.src=url;img.alt="截图";img.onclick=()=>img.classList.toggle("actual")
   el.append(img,close);el.onclick=e=>{if(e.target===el)hide()}
   el.oncancel=hide
   document.body.append(el);el.showModal()
 }
 function strip(k){
   const d=drafts.get(k)
   if(!d)return ""
   const items=d.pics.map((s,i)=>'<div class="shotThumb"><button type="button" data-enlarge="'+i+'" aria-label="预览截图 '+(i+1)+'"><img alt="截图 '+(i+1)+'" src="'+s+'"></button><button type="button" data-remove-shot="'+i+'" aria-label="移除截图 '+(i+1)+'">×</button></div>').join("")
   return items+'<small>'+(d.busy?"正在处理图片…":"成员直接读图 · 截图随会话保存，请遮挡敏感信息")+'</small>'
 }
 function redraw(k){
   for(const box of active(k))box.querySelector(".shotStrip").innerHTML=strip(k)
 }
 async function compress(file,limit){
   if(!/^image\/(png|jpeg|webp|bmp|avif|heic|heif|gif)$/i.test(file.type)||file.size>25*1024*1024)
     throw new Error("请选择不超过 25 MB 的截图或照片。")
   const img=new Image(),url=URL.createObjectURL(file),c=document.createElement("canvas")
   try{
     img.src=url
     await img.decode()
     const w=img.naturalWidth,h=img.naturalHeight
     if(!w||!h||w*h>50000000)throw new Error("图片尺寸过大，请先裁剪。")
     const ctx=c.getContext("2d",{alpha:false})
     for(let s=Math.min(1,2304/Math.max(w,h)),n=0;n<7;n++,s*=.8){
       c.width=Math.max(1,Math.round(w*s));c.height=Math.max(1,Math.round(h*s))
       ctx.fillStyle="#fff";ctx.fillRect(0,0,c.width,c.height)
       ctx.imageSmoothingQuality="high";ctx.drawImage(img,0,0,c.width,c.height)
       const png=n===0?c.toDataURL("image/png"):""
       if(png&&png.length<=limit&&png.startsWith("data:image/png;"))return png
       for(const quality of [.91,.8]){
         const jpg=c.toDataURL("image/jpeg",quality)
         if(jpg.length<=limit&&jpg.startsWith("data:image/jpeg;"))return jpg
       }
     }
     throw new Error("请先裁剪图片，或分开发送。")
   }finally{
     URL.revokeObjectURL(url);c.width=c.height=0
   }
 }
 async function add(k,files){
   if(!files.length)return
   const d=drafts.get(k)||{pics:[]}
   if(d.busy)return warn("请稍等，图片正在处理中。")
   if(files.length+d.pics.length>3)return warn("每条消息最多 3 张截图。")
   drafts.set(k,d);d.busy=true;redraw(k)
   try{
     // Rebalance large earlier pictures so a pasted second image will still fit.
     const limit=Math.floor(max/(files.length+d.pics.length)),out=[]
     for(const pic of d.pics){
       if(pic.length<=limit)out.push(pic)
       else{
         const [head,data]=pic.split(",")
         const blob=new Blob([Uint8Array.from(atob(data),v=>v.charCodeAt(0))],{type:head.split(";")[0].slice(5)})
         out.push(await compress(blob,limit))
       }
     }
     for(const f of files)out.push(await compress(f,limit))
     d.pics=out
   }catch(e){warn(e.name==="Error"?e.message:"无法打开图片，请改用 PNG 或 JPEG 截图。")}
   finally{
     d.busy=false
     if(!d.pics.length&&drafts.get(k)===d)drafts.delete(k)
     redraw(k)
   }
 }
 function picker(){
   return '<button type="button" data-add-shot class="shotAdd small quiet" title="添加截图，可粘贴、拖入或选图" aria-label="添加截图"><svg width="17" height="17" viewBox="0 0 24 24" stroke="currentColor" stroke-width="1.7" fill="none" aria-hidden="true"><rect x="3" y="4" width="18" height="16" rx="3"/><circle cx="8.2" cy="9" r="1.5"/><path d="m3 17 5-4 4 3 4-5 5 6"/></svg>图片</button>'
 }
 function pick(k){
   const input=document.createElement("input")
   input.type="file";input.accept="image/*";input.multiple=true
   input.onchange=()=>add(k,Array.from(input.files))
   input.click()
 }
 function message(m,i){
   const hint=m.vision_source==="codex"?'<small class="shotSource">经 Codex 读图转述</small>':
     m.vision_source==="native"?'<small class="shotSource">'+(m.label==="首轮观点"?"独立读图":"直接读图")+'</small>':""
   return hint+Array.from({length:Math.min(3,m.image_count||0)},(_,n)=>
      '<button class="shotView" type="button" data-shot-index="'+i+'" data-shot-number="'+n+'">查看截图 '+(n+1)+'</button>').join("")
 }
 function clear(k,pics){
   if(pics&&drafts.get(k)?.pics!==pics)return
   drafts.delete(k);redraw(k)
 }
 function payload(k){
   const d=drafts.get(k)
   if(d?.busy){warn("图片还在处理中，请稍后发送。");return null}
   if(!d?.pics.length)return {}
   return {images:d.pics}
 }
 function progress(p,total){
   if(p.mode!=="discussion")return ""
   const jobs=p.queue||p.jobs||[]
   if(!jobs.length||!p.messages.findLast(m=>m.role==="me")?.image_count)return ""
   const pending=jobs.filter(j=>j.task==="首轮观点").length
   if(pending)return (total-pending)+"/"+total+" 已独立读图 · 等全员读完再讨论"
   if(jobs[0].task==="回应分歧")return "全员已独立读图 · 正在互评"
   if(jobs[0].task==="主持汇总")return "互评完成 · 正在汇总"
   return ""
 }
 document.addEventListener("click",async e=>{
   const b=e.target.closest("button")
   if(!b||!warn)return
   if(b.hasAttribute("data-shot-index")){
     const turn=++serial
     try{
       const v=await fetchImage(Number(b.dataset.shotIndex),Number(b.dataset.shotNumber))
       if(serial===turn&&v)preview(v.url)
     }catch(err){if(serial===turn)warn(err.message||"无法载入截图。")}
     return
   }
   const box=wrap(e)
   if(!box)return
   const k=box.dataset.shots,d=drafts.get(k)
   if(b.hasAttribute("data-add-shot"))pick(k)
   if(d&&!d.busy&&b.hasAttribute("data-remove-shot")){
     d.pics=d.pics.filter((_,n)=>n!==Number(b.dataset.removeShot))
     if(!d.pics.length)clear(k)
     else redraw(k)
   }
   if(d&&b.hasAttribute("data-enlarge"))preview(d.pics[Number(b.dataset.enlarge)])
 })
 function files(data){
   if(!data)return []
   if(data.files?.length)return Array.from(data.files)
   return Array.from(data.items||[]).filter(x=>x.kind==="file").map(x=>x.getAsFile()).filter(Boolean)
 }
 document.addEventListener("paste",e=>{
   const box=wrap(e),pics=files(e.clipboardData)
   if(!box||!pics.length)return
   e.preventDefault();add(box.dataset.shots,pics)
 })
 document.addEventListener("dragover",e=>{
   if(!e.dataTransfer?.types.includes("Files"))return
   e.preventDefault();wrap(e)?.classList.add("shotOver")
 })
 document.addEventListener("dragleave",e=>wrap(e)?.classList.remove("shotOver"))
 document.addEventListener("drop",e=>{
   const pics=files(e.dataTransfer)
   if(!pics.length)return
   e.preventDefault()
   const box=wrap(e)
   if(!box)return warn?.("请将截图拖到消息输入框内。")
   box.classList.remove("shotOver");add(box.dataset.shots,pics)
 })
 function reset(){hide();drafts.clear()}
 return {init,hide,strip,picker,message,payload,clear,progress,reset}
})()
