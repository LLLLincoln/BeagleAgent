"""Server2 Google transport. Only the short-lived access token enters rclone."""
import json
from pathlib import Path
import secrets
import subprocess
import threading
import time
from urllib.parse import urlencode

import drive
import portable08 as fmt
from lab import require
from server2.store07 import ServerDrive

BIN=Path.home()/".local/bin/rclone"
FIELDS=drive.FIELDS+",name,size,sha256Checksum"


class Client(drive.Client):
    def __init__(self,expected,credentials,token,create=False):
        self.credentials=credentials
        self.token=token
        self.lock=threading.RLock()
        self.folder=self._folder("root","BeagleAgent",create and not expected)
        if expected and self.folder!=expected:
            raise drive.DriveError("请使用原来的 Google 账号和 BeagleAgent 项目。")
        self.epoch=""
        self.workspace=""

    def _list(self,parent,name=None):
        q=f"'{parent}' in parents and trashed=false"
        if name:
            q+=f" and name='{fmt.safe(name)}'"
        opts=dict(q=q,spaces="drive",pageSize=200,fields="nextPageToken,incompleteSearch,files("+FIELDS+")")
        items={}
        while True:
            page=self._meta("?"+urlencode(opts))
            fmt.check(not page.get("incompleteSearch"),"Drive 返回不完整的目录列表")
            for item in page["files"]:
                fmt.check(item["name"] not in items,"发现同名对象，暂停云端写入")
                items[item["name"]]=item
            if not page.get("nextPageToken"):
                return items
            opts["pageToken"]=page["nextPageToken"]

    def _folder(self,parent,name,create):
        item=self._list(parent,name).get(name)
        if not item:
            fmt.check(create,"找不到原云端目录，请检查账号和授权；不会自行初始化")
            item=self._meta("?fields="+drive.FIELDS,"POST",
                            dict(name=name,parents=[parent],mimeType=drive.FOLDER,appProperties=drive.MARK))
        return drive.private_id(item,drive.FOLDER)

    def _dir(self,path,create=False):
        root=self._meta("/"+self.folder+"?fields="+drive.FIELDS)
        fmt.check(drive.private_id(root,drive.FOLDER)==self.folder)
        parent=self.folder
        for name in fmt.safe(path).split("/"):
            parent=self._folder(parent,name,create)
        return parent

    def names(self,folder):
        items=self._list(self._dir(folder))
        for item in items.values():
            self._file(item)
        return list(items)

    def _file(self,item):
        fmt.check(not item["mimeType"].startswith("application/vnd.google-apps."),"不允许 Drive 快捷方式或文档")
        return drive.private_id(item,item["mimeType"])

    def _read(self,item,limit):
        ident=self._file(item)
        fmt.check(0<int(item["size"])<=min(limit,fmt.LIMIT))
        data=self._request("/drive/v3/files/"+ident+"?alt=media",limit=limit+1)[0]
        fmt.check(len(data)==int(item["size"]))
        return data

    def read(self,path,limit):
        folder,name=fmt.safe(path).rsplit("/",1)
        item=self._list(self._dir(folder),name).get(name)
        if not item:
            raise FileNotFoundError("Drive 中缺少归档对象")
        return self._read(item,limit)

    def guard(self):
        items=self._list(self._dir("Workspace/Epochs"))
        fmt.check(fmt.head(items)==self.epoch,"当前服务器已失去主节点资格")
        fmt.check(self._read(items[self.epoch+".json"],4096)==fmt.marker(self.epoch,self.workspace),
                  "云端身份与当前工作空间不符")

    def claim(self,workspace,epoch,previous=None):
        fmt.marker(epoch,workspace)
        folder=self._dir("Workspace/Epochs",not previous)
        names=self._list(folder)
        if previous:
            self.workspace,self.epoch=workspace,previous
            self.guard()
            fmt.check(int(fmt.EPOCH.fullmatch(epoch)[1])==len(names)+1)
        else:
            fmt.check(not names and epoch.startswith("Epoch-000001_"),"已有工作空间，请从备份恢复")
        self.workspace,self.epoch=workspace,epoch
        self._write(fmt.epoch_path(epoch),fmt.marker(epoch,workspace))
        self.guard()
        if not previous:
            self._write("Recovery/README.md",fmt.GUIDE.encode())

    def put(self,path,data):
        fmt.safe(path)
        fmt.check(path.startswith(self.epoch+"/") or path=="Blobs/SHA256/"+fmt.digest(data))
        self.guard()
        return self._write(path,data)

    def _write(self,path,data):
        fmt.check(0<len(data)<=fmt.LIMIT)
        folder,name=path.rsplit("/",1)
        parent=self._dir(folder,True)
        item=self._list(parent,name).get(name)
        ref=fmt.reference(path,data)
        # Small commit records are published atomically as multipart objects.
        commit=folder.endswith(("Restore_Index","Epochs","Recovery"))
        if not item:
            meta=dict(name=name,parents=[parent],mimeType="application/octet-stream",
                      appProperties=dict(drive.MARK,expected=ref["sha256"]))
            if commit:
                boundary=secrets.token_hex(24)
                sep=b"--"+boundary.encode()
                body=(sep+b"\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"+fmt.encode(meta)+
                      b"\r\n"+sep+b"\r\nContent-Type: application/octet-stream\r\n\r\n"+data+
                      b"\r\n"+sep+b"--\r\n")
                raw,_=self._request("/upload/drive/v3/files?uploadType=multipart&fields="+FIELDS,
                    "POST",body,{"Content-Type":"multipart/related; boundary="+boundary})
                item=json.loads(raw)
            else:
                item=self._meta("?fields="+FIELDS,"POST",meta)
        ident=self._file(item)
        fmt.check(item["appProperties"].get("expected")==ref["sha256"],"同名文件与原归档不一致")
        if not commit and not int(item.get("size",0)):
            self._pipe(parent,name,"rcat",len(data),data)
        result=self._list(parent,name)[name]
        fmt.check(self._file(result)==ident and int(result["size"])==len(data),"云端文件标识或大小不符")
        sha=result.get("sha256Checksum") or fmt.digest(self._read(result,len(data)))
        fmt.check(sha==ref["sha256"],"云端校验失败，保留待上传版本")
        return ref

    def _pipe(self,folder,name,mode,size,data=None):
        access=self._access()
        expires=time.time()+max(1,self.token["deadline"]-time.monotonic()+90)
        token=dict(access_token=access,token_type="Bearer",
                   expiry=time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime(expires)))
        env={"HOME":str(Path.home()),"PATH":"/usr/bin:/bin","LC_ALL":"C.UTF-8",
             "RCLONE_CONFIG_BEAGLE_TYPE":"drive","RCLONE_CONFIG_BEAGLE_SCOPE":"drive.file",
             "RCLONE_CONFIG_BEAGLE_CLIENT_ID":self.credentials["client_id"],
             "RCLONE_CONFIG_BEAGLE_ROOT_FOLDER_ID":folder,
             "RCLONE_CONFIG_BEAGLE_TOKEN":json.dumps(token)}
        args=[str(BIN),mode,"beagle:"+name,"--config","/dev/null","--retries","1",
              "--low-level-retries","2","--contimeout","10s","--timeout","30s",
              "--drive-skip-shortcuts","--log-level","ERROR","--stats","0"]
        args+=["--size",str(size)] if mode=="rcat" else ["--count",str(size+1)]
        try:
            result=subprocess.run(args,input=data or b"",stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                  timeout=65,env=env,close_fds=True)
        except (OSError,subprocess.TimeoutExpired):
            raise drive.DriveError("Server2 无法运行 rclone 或传输超时。") from None
        if result.returncode:
            if b"401" in result.stderr:
                self.token["deadline"]=0
            raise drive.DriveError("rclone "+("上传" if mode=="rcat" else "回读")+
                                   "未完成，退出码 "+str(result.returncode)+"。请检查授权与网络。")
        return result.stdout

def renew(grant):
    creds=grant["credentials"]
    try:
        token=drive.token_exchange(dict(creds,refresh_token=grant["refresh_token"],grant_type="refresh_token"))
    except drive.DriveError:
        raise drive.DriveError("Google 续期失败，请在 Server2 运行 Beagle --drive。") from None
    token.setdefault("refresh_token",grant["refresh_token"])
    return token


class RcloneDrive(ServerDrive):
    def __init__(self,room,directory):
        super().__init__(room,directory)
        self.path=directory/"google-drive-08.json"
        self.assigned=set()
        self.epoch=""
        self.last_revision=""

    def make_client(self,expected,grant):
        client=Client(expected,grant["credentials"],renew(grant))
        client.workspace=grant["workspace"]
        client.epoch=grant["epoch"]
        client.guard()
        return client

    def confirmed(self,client):
        # The terminal has already saved the private device grant before reload.
        self.epoch=client.epoch

    def assign(self,p):
        require(self.epoch and self.state=="ready","Google Drive 尚未连接。请在 Server2 终端运行 Beagle --drive。")
        p["storage"]="drive"

    def view(self):
        return dict(super().view(),transport="rclone",scope="drive.file",layout=fmt.KINDS,
                    epoch=self.epoch,revision=self.last_revision,count=len(self.assigned))
