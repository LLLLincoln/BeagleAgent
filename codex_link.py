"""ChatGPT-authenticated Codex CLI, with ephemeral turns and RAM-only runtime storage."""
import sys
sys.dont_write_bytecode = True
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import threading
import time
from contextlib import contextmanager

ROOT = Path(__file__).resolve().parent
HIDDEN = getattr(subprocess,"CREATE_NO_WINDOW",0)
DEFAULT = "gpt-6.3-astra"
LEVELS = ("none","minimal","low","medium","high","xhigh","max")
DISCOVERY_TTL=900
_live={}


class Unavailable(Exception):
    """Only display-safe explanations, never raw stderr or session data."""


def timed_out(seconds):
    return Unavailable(f"等待 {seconds:g} 秒超时，已停止本次调用，未自动重试。")


def system_env():
    # Pass only the required OS settings. No API keys, endpoints, enclosing
    # agent sessions, approval overrides, debug logging or caller credentials.
    keep = {"PATH","PATHEXT","SYSTEMROOT","SYSTEMDRIVE","WINDIR","COMSPEC","TEMP","TMP","TMPDIR",
            "USERPROFILE","HOME","HOMEDRIVE","HOMEPATH","USERNAME","USER","APPDATA","LOCALAPPDATA",
            "PROGRAMFILES","PROGRAMFILES(X86)","PROGRAMDATA","LANG","LC_ALL","SSL_CERT_FILE",
            "SSL_CERT_DIR","HTTPS_PROXY","NO_PROXY","HTTP_PROXY","ALL_PROXY","CODEX_HOME"}
    return {k:v for k,v in os.environ.items() if k.upper() in keep}


def run_local(cmd):
    try:
        result=subprocess.run(cmd,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                              timeout=20,cwd=ROOT,env=system_env(),creationflags=HIDDEN)
    except (OSError,subprocess.TimeoutExpired):
        raise Unavailable("无法启动本机依赖，已暂停。") from None
    if result.returncode:
        return ""
    return result.stdout.decode("utf-8",errors="replace").strip()


def cli():
    exe=shutil.which("codex.exe" if os.name=="nt" else "codex")
    if not exe or not Path(exe).is_file():
        raise Unavailable("没有找到本机 Codex CLI。")
    return str(Path(exe).resolve())


def account():
    exe=cli()
    if "Logged in using ChatGPT" not in run_local([exe,"login","status"]).splitlines():
        raise Unavailable("请先用 ChatGPT 登录本机 Codex CLI。禁止 API Key 回退。")
    return exe


def codex_models(raw):
    rows=json.loads(raw)
    result={}
    for m in rows.get("models",[]) if isinstance(rows,dict) else rows:
        if not isinstance(m,dict):
            continue
        name=m.get("slug","")
        if m.get("visibility")!="list" or not isinstance(name,str) or not re.fullmatch(r"gpt-[a-z0-9.\-]{1,64}",name):
            continue
        allowed=[v.get("effort") for v in m.get("supported_reasoning_levels",[]) if isinstance(v,dict)]
        levels=[x for x in LEVELS if x in allowed]
        if levels:
            result[name]=levels
    return result


def catalog():
    home=Path(os.environ.get("CODEX_HOME",Path.home()/".codex"))
    try:
        return codex_models((home/"models_cache.json").read_bytes())
    except (OSError,KeyError,TypeError,ValueError,AttributeError):
        return {}


def discover(exe,folder,env):
    env=dict(env,CODEX_SQLITE_HOME=str(folder/"db"))
    cmd=[exe,"--no-daemon","-c","log_dir="+json.dumps(str(folder/"diagnostics")),
         "-c",'history.persistence="none"',"debug","models"]
    result=subprocess.run(cmd,env=env,cwd=folder,capture_output=True,stdin=subprocess.DEVNULL,
                          timeout=30,creationflags=HIDDEN)
    return codex_models(result.stdout) if not result.returncode else {}


def probe():
    global _live
    out={"ready":False,"models":catalog(),"version":"","error":"","source":"cache","checked_at":time.time()}
    try:
        exe=account()
        out["version"]=run_local([exe,"--version"]).splitlines()[-1]
        help_text=run_local([exe,"exec","--help"])
        if not all(arg in help_text for arg in ("--ephemeral","--ignore-user-config","--json")):
            raise Unavailable("当前 Codex CLI 缺少临时会话支持。")
        try:
            with ram_workspace() as folder:
                found=discover(exe,folder,system_env())
            if found:
                out.update(models=found,source="cli")
        except (Unavailable,OSError,ValueError,TypeError,subprocess.TimeoutExpired):
            pass
        _live=dict(out["models"])
        if not out["models"]:
            raise Unavailable("无法读取本机 Codex 模型列表。请先在 CLI 中更新模型选择。")
        out["ready"]=True
    except (Unavailable,IndexError) as error:
        out["error"]=str(error) or "无法确认 Codex 版本。"
    return out


@contextmanager
def ram_workspace():
    # On Windows only the tmpfs volume is provided by WSL. All model
    # requests are made by the user's installed Windows codex.exe.
    prefix=[]
    base=Path("/dev/shm")
    if os.name=="nt":
        distro=os.environ.get("BEAGLE_WSL_DISTRO","Ubuntu-22.04")
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,79}",distro):
            raise Unavailable("本机内存盘配置无效。")
        prefix=[str(Path(os.environ["SystemRoot"])/"System32"/"wsl.exe"),"--distribution",distro,"--exec"]
        base=Path(f"//wsl.localhost/{distro}/dev/shm")
    mount=run_local(prefix+["/usr/bin/findmnt","-n","-T","/dev/shm","-o","TARGET,FSTYPE"])
    if mount.split() not in (["/dev/shm","tmpfs"],["/dev/shm","ramfs"]):
        raise Unavailable("未检测到受支持的本机内存盘。不会改用磁盘保存记录。")
    name=run_local(prefix+["/usr/bin/mktemp","-d","/dev/shm/beagleagent.XXXXXXXXXX"])
    if not re.fullmatch(r"/dev/shm/beagleagent\.[a-zA-Z0-9]{10}",name):
        raise Unavailable("无法分配私有内存目录，已暂停。")
    folder=base/Path(name).name
    if folder.parent!=base or not folder.is_dir() or folder.is_symlink():
        raise Unavailable("无法校验内存目录，已暂停。")
    try:
        yield folder
    finally:
        # Only this private, random, verified tmpfs directory is released.
        if folder.parent==base and folder.is_dir() and not folder.is_symlink():
            shutil.rmtree(folder,ignore_errors=True)


def command(exe,folder,model,effort,planning=False):
    env=system_env()
    env["CODEX_SQLITE_HOME"]=str(folder/"db")
    args=[exe,"--no-daemon","exec","--ephemeral","--ignore-user-config","--skip-git-repo-check",
          "--sandbox","read-only","--color","never","--json","-m",model]
    cfg={"history.persistence":"none","sqlite_home":str(folder/"db"),"log_dir":str(folder/"diagnostics"),
         "forced_login_method":"chatgpt","model_provider":"openai","model_reasoning_effort":effort,
         "approval_policy":"never","analytics.enabled":False,"web_search":"disabled","project_doc_max_bytes":0}
    for k,v in cfg.items():
        args.extend(["-c",k+"="+json.dumps(v,ensure_ascii=False)])
    for feature in ("shell_tool","shell_snapshot","apps","plugins","hooks","multi_agent","image_generation",
                    "computer_use","browser_use","memories","daemon_auto_start"):
        args.extend(["--disable",feature])
    args.extend(["--output-schema",str(ROOT/("plan.schema.json" if planning else "reply.schema.json")),"-"])
    return args,env


def failure(raw):
    s=raw.lower()
    if any(x in s for x in ("usage limit","rate limit","insufficient_quota","quota exceeded","429","credits")):
        return "订阅用量受限。已暂停，请等额度恢复后重试，不会切换到 API。"
    if any(x in s for x in ("401","unauthorized","log in","invalid token","refresh_token")):
        return "Codex 登录失效，请重新用 ChatGPT 登录。"
    if any(x in s for x in ("not supported","not available","invalid model","reasoning effort")):
        return "当前账户不支持所选模型或推理档位。请核对 CLI 可用范围。"
    if any(x in s for x in ("connect","network","connection","dns","stream disconnected")):
        return "Codex 网络连接失败。请检查本机连接后重试。"
    return "Codex CLI 没有返回完整结果。未自动重试或改用 API。"


def reported(meta,source,*,combined=False):
    """Read structured transport fields only, never text or agent-authored JSON."""
    if not isinstance(source,dict):
        return
    model=source.get("model") or source.get("model_id") or source.get("model_slug")
    effort=source.get("effort") or source.get("reasoning_effort") or source.get("reasoningEffort")
    if not effort and isinstance(source.get("reasoning"),dict):
        effort=source["reasoning"].get("effort")
    if isinstance(effort,dict):
        effort=effort.get("level")
    if isinstance(model,str) and re.fullmatch(r"(gpt|gemini|claude)-[a-z0-9.\-]{1,80}",model):
        if combined and model.rsplit("-",1)[-1] in LEVELS:
            model,suffix=model.rsplit("-",1)
            effort=effort or suffix
        meta["actual_model"]=model
    if isinstance(effort,str) and effort.lower() in (*LEVELS,"ultra","persistent"):
        meta["actual_effort"]=effort.lower()


def parse_response(code,stdout,stderr):
    messages=[]
    complete=False
    usage={}
    meta={}
    errors=[]
    for line in stdout.splitlines():
        try:
            e=json.loads(line)
        except ValueError:
            continue
        if not isinstance(e,dict):
            continue
        item=e.get("item") or {}
        if e.get("type") in ("thread.started","turn.started","turn.completed","response.completed","session.configured"):
            for source in (e,e.get("turn"),e.get("response"),e.get("usage")):
                reported(meta,source)
        if e.get("type")=="item.completed" and item.get("type")=="agent_message":
            messages.append(item.get("text",""))
        if e.get("type")=="turn.completed":
            complete=True
            usage=e.get("usage") or {}
        if e.get("type") in ("error","turn.failed"):
            errors.append(str(e.get("message") or e.get("error") or ""))
    if code or not complete or not messages or not messages[-1].strip():
        raise Unavailable(failure(" ".join(errors)+" "+stderr.decode(errors="replace")))
    return messages[-1].strip(),dict(meta,**{k:int(usage.get(k,0) or 0) for k in ("input_tokens","output_tokens","cached_input_tokens")})


def request(prompt,model,effort,cancel,timeout=None,planning=False,images=None):
    if effort not in (_live or catalog()).get(model,[]):
        raise Unavailable("所选模型或推理档位未出现在本机 CLI 目录中。")
    exe=account()
    with ram_workspace() as folder:
        args,env=command(exe,folder,model,effort,planning)
        if images:
            import images09
            args[3:3]=images09.for_codex(folder,images)
        if cancel.is_set():
            raise Unavailable("已停止。")
        try:
            proc=subprocess.Popen(args,cwd=ROOT,env=env,stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                                  stderr=subprocess.PIPE,creationflags=HIDDEN)
        except OSError:
            raise Unavailable("无法启动本机 Codex CLI。") from None
        # Ordinary turns have no wall-clock deadline. Diagnostics may opt into one.
        end=None if timeout is None else time.monotonic()+timeout
        data=prompt.encode("utf-8")
        try:
            while True:
                if cancel.is_set():
                    raise Unavailable("本次讨论已取消。")
                if end is not None and time.monotonic()>=end:
                    raise timed_out(timeout)
                try:
                    out,err=proc.communicate(data,timeout=.45)
                    break
                except subprocess.TimeoutExpired:
                    data=None
            raw,usage=parse_response(proc.returncode,out,err)
            if images:
                usage["vision_source"]="native"
            return raw,usage
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate()


if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    print(probe())
    if sys.argv[1:]==["--smoke"]:
        print(request("Put OK in the text field and use the discussion stance. Do not use tools.","gpt-6-luna","medium",threading.Event(),120))
