"""Private Drive snapshots. No sync folder, local config, output logs or disk queue."""
import base64
import hashlib
import http.client
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import re
import secrets
import threading
import time
from urllib.parse import parse_qs, urlencode, urlsplit
import webbrowser

from lab import require, unique


INDEX="drive-index-v1"
FOLDER="application/vnd.google-apps.folder"
ID=re.compile(r"[a-zA-Z0-9_-]{8,160}")
LIMIT=32*1024*1024
SCOPE="https://www.googleapis.com/auth/drive.file"
FIELDS="id,shared,ownedByMe,trashed,mimeType,appProperties"
MARK={"beagle":"v1"}


class DriveError(Exception):
    """Only fixed user-facing messages may leave this module."""


def digest(data):
    return hashlib.sha256(data).hexdigest()


def desktop_client(params):
    require(isinstance(params,dict) and set(params)=={"action","scope","client_id","client_secret"}
            and params["action"]=="connect" and params["scope"]=="new","仅支持启用后新建的会话。")
    ident,secret=params["client_id"],params["client_secret"]
    require(isinstance(ident,str) and re.fullmatch(r"[0-9]+-[A-Za-z0-9_-]+\.apps\.googleusercontent\.com",ident)
            and isinstance(secret,str) and re.fullmatch(r"[A-Za-z0-9_-]{12,160}",secret),
            "请选择 Google Cloud 下载的桌面应用 OAuth JSON。")
    return dict(client_id=ident,client_secret=secret)


class Callback(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        url=urlsplit(self.path)
        query=parse_qs(url.query)
        state=query.get("state",[""])[0]
        ok=(self.headers.get("Host")==f"127.0.0.1:{self.server.server_port}" and url.path=="/"
            and state.isascii() and secrets.compare_digest(state,self.server.state))
        if ok:
            self.server.code=query.get("code",[""])[0]
        self.send_response(200 if ok else 400)
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("Content-Security-Policy","default-src 'none'")
        self.send_header("Content-Type","text/plain; charset=utf-8")
        self.end_headers()
        message="授权请求已返回，请关闭此页面并在 BeagleAgent 查看目录状态。" if ok else "无效的回调。"
        self.wfile.write(message.encode())


class CallbackServer(HTTPServer):
    code=None
    def get_request(self):
        sock,addr=super().get_request()
        sock.settimeout(3)
        return sock,addr

    def handle_error(self,*args):
        pass


def token_exchange(params):
    conn=http.client.HTTPSConnection("oauth2.googleapis.com",timeout=18)
    try:
        conn.request("POST","/token",urlencode(params).encode(),{"Content-Type":"application/x-www-form-urlencoded"})
        response=conn.getresponse()
        if response.status!=200:
            raise DriveError("Google 未接受授权，请检查桌面应用配置和测试用户。")
        token=json.loads(response.read(65536))
        if (not token.get("access_token") or token.get("token_type","").lower()!="bearer"
                or token.get("scope",SCOPE)!=SCOPE):
            raise DriveError("授权范围不匹配，请使用仅含 drive.file 权限的独立应用。")
        token["deadline"]=time.monotonic()+int(token["expires_in"])-90
        return token
    finally:
        conn.close()


def pkce():
    # OAuth PKCE: the only encoded data is the one-time verifier's SHA-256 digest.
    verifier=secrets.token_urlsafe(64)
    challenge=base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    return verifier,challenge


def browser_code(client_id,challenge):
    with CallbackServer(("127.0.0.1",0),Callback) as callback:
        callback.state=secrets.token_urlsafe(32)
        callback.timeout=.5
        redirect=f"http://127.0.0.1:{callback.server_port}/"
        query=dict(client_id=client_id,redirect_uri=redirect,response_type="code",
                   scope=SCOPE,access_type="offline",prompt="select_account consent",state=callback.state,
                   code_challenge_method="S256",code_challenge=challenge)
        if not webbrowser.open("https://accounts.google.com/o/oauth2/v2/auth?"+urlencode(query),new=2):
            raise DriveError("无法打开 Google 授权页，请确认 Windows 默认浏览器设置。")
        deadline=time.monotonic()+300
        while callback.code is None and time.monotonic()<deadline:
            callback.handle_request()
        if not callback.code:
            raise DriveError("Google 授权已取消或超过 5 分钟，请重新连接。")
    return callback.code,redirect


def authorize(credentials):
    verifier,challenge=pkce()
    code,redirect=browser_code(credentials["client_id"],challenge)
    return token_exchange(dict(credentials,code=code,redirect_uri=redirect,
                               code_verifier=verifier,grant_type="authorization_code"))


def private_id(item,mime):
    if (not ID.fullmatch(item.get("id","")) or item.get("ownedByMe") is not True
            or item.get("shared") is not False or item.get("trashed") is not False
            or item.get("mimeType")!=mime or item.get("appProperties",{}).get("beagle")!="v1"):
        raise DriveError("文件或目录并非有效的私有归档，请检查所有权、共享和回收站。")
    return item["id"]


class Client:
    """One user's desktop OAuth client. All I/O goes directly to Google's endpoints."""
    def __init__(self,expected,credentials,token=None):
        self.credentials=credentials
        self.token=token if token is not None else authorize(credentials)
        root=self._folder("root","BeagleAgent",not expected)
        self.folder=self._folder(root,"logs",not expected)
        if expected and self.folder!=expected:
            raise DriveError("归档目录与原记录不符，请使用原 Google 账号和 OAuth 项目。")

    def _access(self):
        if time.monotonic()>=self.token["deadline"]:
            refresh=self.token.get("refresh_token")
            if not refresh:
                raise DriveError("授权已到期，请重新连接 Google Drive。")
            self.token=token_exchange(dict(self.credentials,refresh_token=refresh,grant_type="refresh_token"))
            self.token.setdefault("refresh_token",refresh)
        return self.token["access_token"]

    def _request(self,path,method="GET",body=None,headers=None,limit=128*1024):
        conn=http.client.HTTPSConnection("www.googleapis.com",timeout=25)
        try:
            headers=dict(headers or {},Authorization="Bearer "+self._access())
            if isinstance(body,dict):
                headers["Content-Type"]="application/json; charset=utf-8"
                body=json.dumps(body).encode()
            conn.request(method,path,body,headers)
            result=conn.getresponse()
            if result.status not in (200,201):
                raise DriveError({401:"授权已过期，请重新连接 Drive。",
                                  403:"Drive 拒绝访问，请检查 Drive API 是否已启用、权限和剩余空间。",
                                  404:"找不到原归档，请核对账号和目录。",
                                  429:"Drive 请求被限速，稍后再试。"}.get(result.status,"Drive 请求失败，请检查网络后重试。"))
            return result.read(limit),result.getheader("Location")
        finally:
            conn.close()

    def _meta(self,path,method="GET",body=None):
        return json.loads(self._request("/drive/v3/files"+path,method,body)[0])

    def _find(self,parent,name,mime):
        query=(f"'{parent}' in parents and trashed=false and name='{name}' and mimeType='{mime}' "
               "and appProperties has { key='beagle' and value='v1' }")
        result=self._meta("?"+urlencode(dict(q=query,spaces="drive",fields=f"nextPageToken,files({FIELDS})")))
        if result.get("nextPageToken") or len(result["files"])>1:
            raise DriveError("发现重名归档，已暂停。请在 Drive 中核对目录。")
        return private_id(result["files"][0],mime) if result["files"] else None

    def _folder(self,parent,name,create):
        ident=self._find(parent,name,FOLDER)
        if ident:
            return ident
        if not create:
            raise DriveError("未找到原归档，请选择首次连接时的 Google 账号和 OAuth 项目。")
        item=self._meta("?fields="+FIELDS,"POST",dict(name=name,parents=[parent],mimeType=FOLDER,appProperties=MARK))
        return private_id(item,FOLDER)

    def put(self,name,data):
        # Re-check the destination before every write, including shared status.
        if private_id(self._meta("/"+self.folder+"?fields="+FIELDS),FOLDER)!=self.folder:
            raise DriveError("云端目录不匹配。")
        role="application/json"
        ident=self._find(self.folder,name,role)
        path="/upload/drive/v3/files"+("/"+ident if ident else "")+"?uploadType=resumable&fields="+FIELDS
        meta={} if ident else dict(name=name,parents=[self.folder],mimeType=role,appProperties=MARK)
        headers={"X-Upload-Content-Type":role,"X-Upload-Content-Length":str(len(data))}
        _,location=self._request(path,"PATCH" if ident else "POST",meta,headers)
        target=urlsplit(location or "")
        if (target.scheme!="https" or target.netloc!="www.googleapis.com" or
                not target.path.startswith("/upload/drive/v3/files") or not target.query):
            raise DriveError("无法验证 Google 上传地址。")
        response,_=self._request(target.path+"?"+target.query,"PUT",data,{"Content-Type":role})
        saved=private_id(json.loads(response),role)
        if ident and saved!=ident:
            raise DriveError("云端文件标识不匹配。")

    def get(self,name,size):
        ident=self._find(self.folder,name,"application/json")
        if not ident:
            raise DriveError("尚未在 Drive 找到归档文件，请重试。")
        return self._request("/drive/v3/files/"+ident+"?alt=media",limit=size+1)[0]


def validate(ref,ident,folder):
    require(re.fullmatch(r"[0-9a-f]{16}",ident) and ref["id"]==ident and ref["storage"]==INDEX
            and ref["slot"] in ("A","B") and ID.fullmatch(ref["folder"])
            and (not folder or folder==ref["folder"]) and re.fullmatch("[0-9a-f]{64}",ref["sha256"])
            and isinstance(ref["size"],int) and 0<ref["size"]<=LIMIT,"云端索引校验失败。")
    require("kind" not in ref or ref["kind"] in ("direct","group","research"),"未知的会话分类。")


def filename(ref):
    name=ref["id"]+"-"+ref["slot"]+".json"
    return ref["kind"]+"/"+name if "kind" in ref else name


def read_verified(client,ref):
    data=client.get(filename(ref),ref["size"])
    if len(data)!=ref["size"] or digest(data)!=ref["sha256"]:
        raise DriveError("云端内容校验失败，已暂停。请检查文件是否被改动。")
    return data


class Drive:
    """Only new projects opt in. All state changes except network I/O hold Room.lock."""
    def __init__(self,room):
        self.room=room
        self.state="off"
        self.problem=""
        self.client=None
        self.folder=""
        self.refs={}
        self.pending={}
        self.committed=0

    def view(self):
        return dict(state=self.state,problem=self.problem,folder=self.folder,committed=self.committed,
                    count=len(self.refs),pending=len(self.pending),available=bool(self.room.archive))

    def restore(self,refs):
        folder=""
        for ident,ref in refs.items():
            validate(ref,ident,folder)
            folder=ref["folder"]
        self.folder=folder
        self.refs=refs
        if refs:
            self.state="locked"

    def connect(self,params):
        with self.room.lock:
            credentials=desktop_client(params)
            require(not self.room.stopping and self.view()["available"],"请先连接 Server2 索引服务。")
            require(self.room.archive.state in ("ready","drive_error"),"请等待 Server2 索引连接。")
            require(self.state not in ("authorizing","ready") or self.problem,"Drive 已连接或正在授权。")
            self.state="authorizing"
            self.problem=""
            self.room.version=unique()
            threading.Thread(target=self._login,args=(credentials,),name="Drive login",daemon=True).start()
            return self.view()

    def make_client(self,expected,credentials):
        return Client(expected,credentials)

    def confirmed(self,client):
        pass

    def _login(self,credentials):
        message="Google 授权或目录验证未完成，请重新连接。"
        try:
            with self.room.lock:
                expected=self.folder
                missing=[ref for k,ref in self.refs.items() if k not in self.room.projects]
            client=self.make_client(expected,credentials)
            recovered={}
            for ref in missing:
                obj=json.loads(read_verified(client,ref))
                p=obj["project"]
                if obj["schema"]!=1 or p["storage"]!="drive":
                    raise DriveError("归档格式不兼容。")
                recovered[ref["id"]]=self.room.restore_project(ref["id"],p)
            with self.room.lock:
                if self.room.stopping:
                    return
                self.confirmed(client)
                self.folder=client.folder
                self.client=client
                self.room.projects.update(recovered)
                self.state="ready"
                self.problem=""
                self.room.version=unique()
                self.room.archive.changed.set()
            return
        except DriveError as exc:
            message=str(exc)
        except OSError:
            message="无法连接 Google，请检查网络后重试。"
        except Exception:
            pass
        with self.room.lock:
            self.state="error"
            self.problem=message
            self.room.version=unique()

    def assign(self,p):
        require(self.state in ("ready","off"),"请先完成 Google Drive 连接，再创建会话。旧会话仍保存在 Server2。")
        if self.state=="ready":
            p["storage"]="drive"

    def prepare(self,p,rev,event):
        # Alternate two names so a lost acknowledgement never overwrites the
        # last committed version. The archive worker sends revisions in order.
        ident=p["id"]
        slot="B" if self.refs.get(ident,{}).get("slot")=="A" else "A"
        project={k:v for k,v in p.items() if k!="ticket"}
        data=json.dumps(dict(schema=1,event=event,saved=time.time(),project=project),
                        ensure_ascii=False,allow_nan=False,indent=2).encode("utf-8")
        if len(data)>LIMIT:
            raise OverflowError
        ref=dict(id=ident,title="Google Drive · "+ident,messages=[],storage=INDEX,folder=self.folder,
                 slot=slot,sha256=digest(data),size=len(data))
        validate(ref,ident,self.folder)
        self.refs[ident]=ref
        self.pending[rev]=(ref,data)
        return ref

    def push(self,rev):
        with self.room.lock:
            if rev not in self.pending:
                return
            if self.state!="ready":
                raise DriveError("等待重新授权。")
            ref,data=self.pending[rev]
            client=self.client
        try:
            client.put(filename(ref),data)
            read_verified(client,ref)
        except Exception as exc:
            with self.room.lock:
                if self.client is client and self.state=="ready":
                    self.problem=str(exc) if isinstance(exc,DriveError) else "Drive 暂不可用，等待重试。"
                    self.room.version=unique()
            raise DriveError("Drive 尚未确认保存。") from None
        with self.room.lock:
            del self.pending[rev]
            self.problem=""
            self.committed=time.time()
            self.room.version=unique()
