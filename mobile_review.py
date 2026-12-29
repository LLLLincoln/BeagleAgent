"""Optional private review sheets. No public endpoints or email-driven commands."""
import csv
import http.client
import io
import json
import re
import secrets
import smtplib
import ssl
import threading
import time
from email.message import EmailMessage
from urllib.parse import urlencode
from xml.sax.saxutils import escape
from zipfile import ZipFile, ZIP_DEFLATED

import drive
import portable08 as fmt
from lab import require,unique

SHEET="application/vnd.google-apps.spreadsheet"
XLSX="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
LINK="https://docs.google.com/spreadsheets/d/"
LIMIT=512*1024
TITLES={"review":"方案待审核","revise":"分歧待处理","draft":"任务书待锁定"}


def channels(params):
    require(params.get("action")=="enable" and params.get("confirmed") is True,"需要明确确认通知渠道和审核权限。")
    config={}
    if params.get("mail"):
        mail=params["mail"]
        require(isinstance(mail,dict) and set(mail)=={"host","port","sender","recipient","secret"}
                and all(isinstance(mail[k],str) for k in ("host","sender","recipient","secret"))
                and mail["port"] in (465,587) and isinstance(mail["port"],int)
                and re.fullmatch(r"(?:[a-zA-Z0-9-]{1,63}\.)+[a-zA-Z]{2,63}",mail["host"])
                and len(mail["host"])<=253 and re.fullmatch(r"[ -~]{1,256}",mail["secret"])
                and all(re.fullmatch(r"[A-Za-z0-9_.+%-]{1,64}@[a-zA-Z0-9.-]{1,192}\.[A-Za-z]{2,63}",mail[k])
                        for k in ("sender","recipient")),"请检查 SMTP 域名、加密端口、邮箱和授权码。")
        config["mail"]=dict(mail)
    if params.get("wechat"):
        key=params["wechat"]
        require(isinstance(key,str) and re.fullmatch(r"SCT[A-Za-z0-9_-]{12,160}",key),"请填写 Server 酱 Turbo 的 SCT SendKey。")
        config["wechat"]=key
    require(config,"请至少选择一种提醒。")
    return config


def send(channel,title,link):
    # Never receive any project content, review codes or tokens in the message.
    require(title in TITLES.values() and link.startswith(LINK) and drive.ID.fullmatch(link[len(LINK):]),
            "无效的审核入口。")
    subject="BeagleAgent · "+title
    if isinstance(channel,dict):
        msg=EmailMessage()
        msg["From"]=channel["sender"]
        msg["To"]=channel["recipient"]
        msg["Subject"]=subject
        msg.set_content("你有一项"+title+"。\n\n请登录原 Google 账号打开私人审核表。\n"+
                        link+"\n\n打开链接不会批准任务。请勿转发。请勿回复邮件提交决定。")
        tls=ssl.create_default_context()
        host,port=channel["host"],channel["port"]
        client=smtplib.SMTP_SSL(host,port,timeout=18,context=tls) if port==465 else smtplib.SMTP(host,port,timeout=18)
        with client as smtp:
            if port==587:
                smtp.starttls(context=tls)
            smtp.login(channel["sender"],channel["secret"])
            smtp.send_message(msg)
        return
    conn=http.client.HTTPSConnection("sctapi.ftqq.com",timeout=18)
    try:
        body=urlencode(dict(title=subject,channel="9",desp="[用原 Google 账号打开私人审核表]("+link+")"))
        conn.request("POST","/"+channel+".send",body,{"Content-Type":"application/x-www-form-urlencoded"})
        response=conn.getresponse()
        require(response.status==200 and json.loads(response.read(16384)).get("code")==0,"微信提醒提交失败。")
    finally:
        conn.close()


def eligible(p):
    if (p.get("kind")!="research" or p.get("storage")!="drive" or p.get("recovered") or p.get("paused")
        or p.get("queue") or p.get("outbox") or p.get("stage") not in TITLES):
        return False
    if p["stage"]=="draft":
        return bool(p.get("brief"))
    return bool(p.get("proposal")) and set(p["votes"])==set(p["team"])-{p["lead"]}


def text(value):
    return str(value).replace("\r\n","\n").replace("\r","\n").strip()


class Review:
    def __init__(self,p):
        require(eligible(p),"当前没有待审事项。")
        self.version={k:p[k] for k in ("id","round","seq","ticket")}
        self.stage=p["stage"]
        self.key=secrets.token_hex(16)
        self.code=str(secrets.randbelow(90000)+10000)
        self.created=time.time()
        self.expires=self.created+48*3600
        self.sheet=""
        self.sent=set()
        self.failures={}
        self.actions={"结束":"end"}
        if self.stage=="draft":
            self.actions["锁定"]="lock"
        else:
            self.actions["退回"]="revise"
            if self.stage=="review":
                self.actions["采纳"]="approve"
        if any(c.get("engine")=="external" for c in [*p["team"].values(),*p.get("pool",{}).values()]):
            self.actions={k:v for k,v in self.actions.items() if v not in ("lock","revise")}
        tips=" / ".join(x+self.code for x in self.actions)
        self.rows=[["BEAGLE",TITLES[self.stage]],["可用指令",tips],["退回意见",""],["确认指令",""],
            ["如何处理","先读下方内容。退回时先填 B3，最后在 B4 输入上方一条完整指令。请勿改动其他单元格。"],
            ["操作范围","锁定或退回会继续讨论。采纳仅记录决定，不启动实验。结束会关闭本课题。"],
            ["有效至",time.strftime("%Y-%m-%d %H:%M UTC",time.gmtime(self.expires))+" · 进度变更即失效"],
            ["版本",f"R{p['round']} · V{p['seq']} · {self.key[:8]}"],["课题",text(p["title"])],
            ["原始目标",text(p["topic"])],["范围",text(p.get("scope") or "以任务书为准")],
            ["任务书",text(p["brief"])]]
        if self.stage!="draft":
            self.rows.append(["本轮方案",text(p["proposal"])])
            for k,vote in p["votes"].items():
                self.rows.append([text(p["team"][k]["name"]),text(vote["stance"])+" · "+text(vote["text"])])
        self.rows.append(["审核编号","BA-"+self.key])
        fmt.check(not fmt.SECRET.search(fmt.encode(self.rows).decode()) and
                  all(len(cell)<=32000 and not re.search(r"[\x00-\x08\x0b\x0c\x0e-\x1f]",cell)
                      for row in self.rows for cell in row))

    def answer(self,raw):
        if not raw or len(raw)>LIMIT or time.time()>=self.expires:
            return None
        rows=list(csv.reader(io.StringIO(raw.decode("utf-8-sig"),newline=""),strict=True))
        if len(rows)!=len(self.rows) or any(len(row)!=2 for row in rows):
            return None
        note=text(rows[2][1])
        decision=text(rows[3][1])
        rows[2][1]=rows[3][1]=""
        if [[text(cell) for cell in row] for row in rows]!=self.rows:
            return None
        action=next((v for k,v in self.actions.items() if decision==k+self.code),None)
        if not action or (action=="revise" and (not note or len(note)>2000 or fmt.SECRET.search(note))):
            return None
        if action!="revise" and note:
            return None
        return dict(self.version,action=action,**({"text":note} if action=="revise" else {}))

    def xlsx(self):
        """Two phone-sized columns. All cells are literal text including untrusted model output."""
        main="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
        rel="http://schemas.openxmlformats.org/officeDocument/2006/relationships"
        relationships="http://schemas.openxmlformats.org/package/2006/relationships"
        def links(pairs):
            return '<Relationships xmlns="'+relationships+'">'+''.join(
                f'<Relationship Id="rId{i}" Type="{rel}/{kind}" Target="{target}"/>'
                for i,(kind,target) in enumerate(pairs,1))+'</Relationships>'
        xml=[]
        for n,row in enumerate(self.rows,1):
            lines=sum(1+len(line)//15 for line in row[1].split("\n"))
            height=min(409,max(44,lines*20+10))
            cells=[]
            for col,value in zip("AB",row):
                style=1 if n==1 else 2 if n in (3,4) and col=="B" else 3 if col=="A" else 0
                cells.append(f'<c r="{col}{n}" t="inlineStr" s="{style}"><is><t xml:space="preserve">{escape(value)}</t></is></c>')
            xml.append(f'<row r="{n}" ht="{height}" customHeight="1">'+''.join(cells)+'</row>')
        body=io.BytesIO()
        with ZipFile(body,"w",ZIP_DEFLATED) as z:
            z.writestr("[Content_Types].xml",'<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
                '<Default Extension="xml" ContentType="application/xml"/>'+
                ''.join(f'<Override PartName="/xl/{name}.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.{mime}+xml"/>'
                  for name,mime in (("workbook","sheet.main"),("worksheets/sheet1","worksheet"),("styles","styles")))+'</Types>')
            z.writestr("_rels/.rels",links([("officeDocument","xl/workbook.xml")]))
            z.writestr("xl/workbook.xml",f'<workbook xmlns="{main}" xmlns:r="{rel}"><sheets><sheet name="审核" sheetId="1" r:id="rId1"/></sheets></workbook>')
            z.writestr("xl/_rels/workbook.xml.rels",links([("worksheet","worksheets/sheet1.xml"),("styles","styles.xml")]))
            z.writestr("xl/styles.xml",f'<styleSheet xmlns="{main}"><fonts count="2"><font><sz val="11"/></font><font><b/><color rgb="FFFFFFFF"/><sz val="12"/></font></fonts>'
                '<fills count="5"><fill><patternFill patternType="none"/></fill><fill><patternFill patternType="gray125"/></fill>'+
                ''.join('<fill><patternFill patternType="solid"><fgColor rgb="FF'+color+'"/></patternFill></fill>' for color in ("203D6F","E0F6EC","EAF0FC"))+
                '</fills><borders count="1"><border/></borders><cellStyleXfs count="1"><xf/></cellStyleXfs><cellXfs count="4">'+
                ''.join(f'<xf fontId="{font}" fillId="{fill}" borderId="0" xfId="0" numFmtId="49" applyFill="1" applyFont="1" applyNumberFormat="1" applyAlignment="1"><alignment vertical="center" wrapText="1"/></xf>'
                       for font,fill in ((0,0),(1,2),(0,3),(0,4)))+
                '</cellXfs><cellStyles count="1"><cellStyle name="Normal" xfId="0" builtinId="0"/></cellStyles></styleSheet>')
            z.writestr("xl/worksheets/sheet1.xml",f'<worksheet xmlns="{main}"><cols><col min="1" max="1" width="13" customWidth="1"/><col min="2" max="2" width="35" customWidth="1"/></cols><sheetData>'+
                       ''.join(xml)+'</sheetData></worksheet>')
        return body.getvalue()


class Sheets:
    """Use only the app-created file scope and the current writer's private folder."""
    def __init__(self,client):
        self.root=getattr(client,"root",client)
        self.parent=(self.root.epoch+"/" if self.root.epoch else "")+"Mobile_Reviews"

    def guard(self):
        if self.root.epoch:
            self.root.guard()

    def _check(self,page,item):
        ident=drive.private_id(item,SHEET)
        fmt.check(item["appProperties"].get("review")==page.key and (not page.sheet or page.sheet==ident))
        return ident

    def create(self,page):
        self.guard()
        folder=self.root._dir(self.parent,True)
        name="Review-"+page.key
        items=self.root._list(folder,name)
        if name in items:
            return self._check(page,items[name])
        meta=dict(name=name,mimeType=SHEET,parents=[folder],appProperties=dict(drive.MARK,review=page.key))
        token=secrets.token_hex(18)
        sep=b"--"+token.encode()
        body=(sep+b"\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"+fmt.encode(meta)+
              b"\r\n"+sep+b"\r\nContent-Type: "+XLSX.encode()+b"\r\n\r\n"+page.xlsx()+b"\r\n"+sep+b"--\r\n")
        data,_=self.root._request("/upload/drive/v3/files?uploadType=multipart&fields="+drive.FIELDS,
                    "POST",body,{"Content-Type":"multipart/related; boundary="+token})
        return self._check(page,json.loads(data))

    def read(self,page):
        fmt.check(drive.ID.fullmatch(page.sheet))
        def check_owner():
            item=self.root._meta("/"+page.sheet+"?fields="+drive.FIELDS+",version,lastModifyingUser(me)")
            self._check(page,item)
            fmt.check(item.get("lastModifyingUser",{}).get("me") is True,"仅接受文件所有者的操作")
            return item["version"]
        version=check_owner()
        data=self.root._request("/drive/v3/files/"+page.sheet+"/export?mimeType=text%2Fcsv",limit=LIMIT+1)[0]
        fmt.check(version==check_owner(),"审核表仍在编辑中")
        return data


class Notices:
    """New cloud research only. Never put delivery secrets in Room, SQLite or public snapshots."""
    def __init__(self,room,background=True):
        self.room=room
        self.config={}
        self.excluded=set()
        self.pages={}
        self.problem=""
        self.processed=0
        self.transport=Sheets
        self.sender=send
        self.stop=threading.Event()
        self.started=False
        self.background=background

    def view(self):
        with self.room.lock:
            return dict(enabled=bool(self.config),channels=list(self.config),problem=self.problem,
                pending=len(self.pages),processed=self.processed,
                links={ident:LINK+page.sheet for ident,page in self.pages.items() if page.sheet})

    def configure(self,params):
        with self.room.lock:
            require(not self.stop.is_set() and isinstance(params,dict),"提醒配置不可用。")
            if params.get("action")=="disable":
                self.config={}
            else:
                require(not self.config,"如需更改渠道，请先关闭现有提醒。")
                require(self.room.drive.state=="ready" and self.room.drive.client,"请先连接私人 Drive。")
                self.config=channels(params)
            self.excluded=set(self.room.projects)
            self.pages={}
            self.problem=""
            self.room.version=unique()
            if self.config and self.background and not self.started:
                self.started=True
                threading.Thread(target=self._run,daemon=True,name="Beagle private review").start()
            return self.view()

    def close(self):
        self.stop.set()
        with self.room.lock:
            self.config={}
            self.pages={}

    def _run(self):
        while not self.stop.wait(30):
            try:
                self.tick()
            except Exception:
                with self.room.lock:
                    self.problem="审核服务暂不可用，请在工作台处理。"
                    self.room.version=unique()

    def _current(self,page,configuration,client):
        p=self.room.projects.get(page.version["id"])
        return (self.config is configuration and not self.stop.is_set() and self.room.drive.client is client
                and self.room.drive.state=="ready" and p and eligible(p)
                and all(p.get(k)==v for k,v in page.version.items())
                and p["id"] not in self.room.drive.pending and time.time()<page.expires)

    def tick(self):
        room=self.room
        with room.lock:
            config=self.config
            client=room.drive.client
            if not config or not client or room.stopping or room.drive.state!="ready":
                return
            before=self.view()
            active={k:p for k,p in room.projects.items() if k not in self.excluded and k==p["id"] and eligible(p)}
            for ident in list(self.pages):
                if ident not in active:
                    del self.pages[ident]
            for ident,p in active.items():
                page=self.pages.get(ident)
                if not page or any(p[k]!=v for k,v in page.version.items()):
                    self.pages[ident]=Review(p)
            pages=list(self.pages.items())
        transport=self.transport(client)
        issue=""
        for ident,page in pages:
            with room.lock:
                if not self._current(page,config,client):
                    if time.time()>=page.expires:
                        issue="手机审核已过期，请在工作台处理。"
                    continue
            try:
                if not page.sheet:
                    page.sheet=transport.create(page)
                    fmt.check(drive.ID.fullmatch(page.sheet))
                for key,channel in config.items():
                    if key in page.sent:
                        continue
                    with room.lock:
                        if not self._current(page,config,client):
                            break
                    if page.failures.get(key,0)>=3:
                        issue="提醒提交失败，已停止重试。请检查配置或在工作台处理。"
                        continue
                    try:
                        self.sender(channel,TITLES[page.stage],LINK+page.sheet)
                        page.sent.add(key)
                    except Exception:
                        page.failures[key]=page.failures.get(key,0)+1
                        issue="提醒提交失败，请检查授权与配额。单个渠道最多尝试 3 次。"
                answer=page.answer(transport.read(page))
                if not answer:
                    continue
                transport.guard()
                with room.lock:
                    if not self._current(page,config,client):
                        continue
                    if answer["action"] in ("lock","revise") and (room.grant.status().get("active")
                            or getattr(room.grant,"use_grant",False)):
                        issue="API 额度开启时，请在工作台确认涉及新调用的操作。"
                        continue
                    room.perform(answer)
                    self.processed+=1
                    del self.pages[ident]
            except Exception:
                issue="私人审核表未通过检查或暂时不可用，请在工作台核对。"
        with room.lock:
            if self.config is config:
                self.problem=issue
                if before!=self.view():
                    room.version=unique()
