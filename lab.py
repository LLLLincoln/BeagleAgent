"""A small calibration experiment and the BeagleAgent research state machine."""
import csv
import io
import math
import random
import re
import secrets
import time
from statistics import fmean


ROLES = {
    "pi": ("Scout", "科研 PI"),
    "dev": ("Patch", "算法工程师"),
    "critic": ("Maple", "方法评审"),
    "check": ("Iris", "独立核验"),
}
REVIEWERS = ("dev", "critic", "check")
# Planning preferences only. No account or model is contacted by the preview.
PREFERENCES = {
    "pi": ("Codex · GPT-6.3 Astra", "Max"),
    "dev": ("Codex · GPT-6.3 Astra", "Max"),
    "critic": ("Claude · Opus", "可用最高档"),
    "check": ("Gemini · Neon", "可用最高档"),
}
REVIEW_FOCUS = {
    "dev": "检查实现条件、需要改动的位置及最小改动。指出复现所需的输入和对照。",
    "critic": "质疑方法假设，对比已有工作的局限和可改进点。不能仅因已有类似研究而否决。",
    "check": "独立核验指标、基线可比性、数据泄漏与停止条件。明确证据缺口和会阻断实验的问题。",
}
STATES = {"draft": "任务书待确认", "discuss": "讨论中", "review": "提案待审批",
          "run": "实验进行中", "report": "等待实验记录", "final": "成果待审核",
          "done": "已结束", "revise": "待修改", "external": "等待独立评审"}
DEMO = dict(kind="lab", title="跨区域泛化研究", topic="提升模型的跨区域预测精度",
            method="对比三个区域的预测残差，检验区域偏差校准能否降低误差。",
            scope="固定原模型、数据集与划分，只允许调整区域残差校准系数。",
            target="0.32", baseline="原模型，不做残差校准", stop="验证集 RMSE 达标或完成一次获批实验后停止。",
            idea="按区域校准预测残差", alpha=0.75)


def unique():
    return secrets.token_hex(8)


def require(condition, msg):
    if not condition:
        raise ValueError(msg)


def clean(value, limit=3000):
    require(isinstance(value, str), "请提供文本。")
    value = re.sub(r'[\x00-\x08\x0b-\x1f\x7f]', '', value).strip()
    require(0 < len(value) <= limit, f"请填写内容，最多 {limit} 个字符。")
    return value


def number(x, lower, upper):
    try:
        v = float(x)
    except (TypeError, ValueError, OverflowError):
        raise ValueError("请填写有效数值。") from None
    require(lower <= v <= upper, f"数值应在 {lower} 到 {upper} 之间。")
    return v


def dataset(raw=""):
    # No external files. Each observation is a residual on the frozen base model.
    require(isinstance(raw,str), "请提供 UTF-8 CSV 文本。")
    if not raw:
        rnd = random.Random(76)
        return {name: {split: [bias + rnd.gauss(0, .22) for _ in range(n)]
                       for split, n in (("train", 64), ("val", 32))}
                for name, bias in [("区域 A", .12), ("区域 B", -.45), ("区域 C", .89)]}
    try:
        return read_groups(csv.DictReader(io.StringIO(clean(raw.replace("\r\n","\n").replace("\r","\n"), 240000).lstrip("\ufeff")),strict=True))
    except csv.Error:
        raise ValueError("无法解析 CSV，请检查列、引号与单元格长度。") from None


def read_groups(rows):
    require(rows.fieldnames and {"region", "split", "observed", "predicted"} <= set(rows.fieldnames),
            "CSV 必须含 region、split、observed、predicted 四列。")
    require(len(set(rows.fieldnames))==len(rows.fieldnames), "CSV 列名不能重复。")
    groups = {}
    for i, row in enumerate(rows):
        require(i < 4000, "最多支持 4,000 行。")
        area, split = clean(row["region"], 24), row["split"]
        require(split in ("train", "val"), "split 仅支持 train 或 val。")
        group = groups.setdefault(area, {"train": [], "val": []})
        group[split].append(number(row["observed"], -1e6, 1e6) - number(row["predicted"], -1e6, 1e6))
    require(2 <= len(groups) <= 10, "请提供 2 至 10 个区域。")
    require(all(len(x) >= 2 for g in groups.values() for x in g.values()),
            "每个区域至少需要 2 行 train 和 2 行 val。")
    return groups


def measure(data, alpha):
    parts, errors = [], []
    for region, g in data.items():
        bias = fmean(g["train"])
        corrected = [x - alpha * bias for x in g["val"]]
        errors.extend(corrected)
        parts.append(dict(name=region, train=len(g["train"]), val=len(corrected),
                          bias=bias, rmse=math.sqrt(fmean(x*x for x in corrected))))
    return dict(alpha=alpha, areas=parts, rmse=math.sqrt(fmean(x*x for x in errors)),
                count=len(errors))


def verify(data, result):
    # Recompute from original pairs using a different aggregation, never from rounded UI values.
    total, count = 0.0, 0
    if len(result["areas"]) != len(data):
        return False
    for (name,g), area in zip(data.items(),result["areas"]):
        shift = sum(g["train"]) / len(g["train"]) * result["alpha"]
        squared = sum((obs-shift)**2 for obs in g["val"])
        if (name != area["name"] or len(g["train"]) != area["train"] or len(g["val"]) != area["val"]
                or not math.isclose((squared/len(g["val"]))**.5, area["rmse"], abs_tol=1e-9)):
            return False
        total += squared
        count += len(g["val"])
    return count == result["count"] and math.isclose((total/count)**.5, result["rmse"], abs_tol=1e-9)


def post(p, who, msg, tag="", at=None):
    p["messages"].append(dict(who=who, text=msg, at=at or time.time(), tag=tag))


def log(p, msg):
    p["events"].append(dict(at=time.time(), text=msg))


def move(p, stage):
    p.update(stage=stage, ticket=unique(), step=0, due=time.time()+1.25)


def project(form=None):
    sample = form is None
    b = dict(DEMO if sample else form)
    require(b.get("kind") in ("lab","manual"),"请先选择项目类型。")
    lab = b.get("kind") == "lab"
    if lab:
        b.update({k:DEMO[k] for k in ("scope","baseline","stop","idea")})
    p = dict(id=unique(), version=0, draft=1, seq=1, messages=[], events=[], history=[],
             votes={}, paused=False, online=True, result=None, base=None,
             sample=sample, reason="", remarks=[], approved=None, nodes=dict(pi="hub",dev="hub",critic="peer",check="peer"))
    p["brief"] = {k: clean(b.get(k), 50 if k=="title" else 800) for k in
                  ("title","topic","method","scope","target","baseline","stop","idea")}
    p["brief"]["kind"] = "lab" if lab else "manual"
    p["preferences"] = {r:dict(model=model,effort=effort) for r,(model,effort) in PREFERENCES.items()}
    if lab:
        p["brief"]["target"] = str(number(b["target"], 0, 1e7))
        p["data"] = dataset(b.get("csv", ""))
        p["source"] = "导入 CSV" if b.get("csv") else "合成数据 · seed 76"
        p["alpha"] = number(b.get("alpha", .75), .01, 1)
    else:
        p["source"] = "研究者提供"
    p["idea"]=p["brief"].pop("idea")
    move(p, "draft")
    post(p,"pi","我已整理好任务书。请核对研究目标、边界和停止条件。锁定后只开始评审，新增实验仍需单独批准。")
    if sample:
        p["messages"].clear()
        lock(p)
        while p["stage"] == "discuss":
            advance(p, force=True)
        now = time.time()
        for i, item in enumerate(p["messages"]):
            item["at"] = now - (len(p["messages"])-i)*42
    return p


def lock(p):
    b = p["brief"]
    p["version"] = 1
    log(p, "体验项目预置任务书 v1.0" if p["sample"] else "研究者锁定任务书 v1.0")
    if b["kind"] == "lab":
        base = p["base"] = measure(p["data"],0)
        require(verify(p["data"],base), "基线复算未通过。")
        log(p, f"只读复核基线 · {base['count']} 条验证记录 · RMSE {base['rmse']:.6f}")
        if base["rmse"] <= float(b["target"]):
            move(p,"final")
            p["reason"] = "基线已达到锁定目标，未新增实验。"
            post(p,"pi",p["reason"],"已达标")
            return
        post(p,"pi",f"目标是把验证集 RMSE 降到 {b['target']} 以下。先定位误差来源，保持模型和数据划分不变。","任务书已锁定")
        move(p,"discuss")
    else:
        post(p,"pi","已锁定研究范围。三位评审可以分别领取任务，提交实现、方法与核验意见。不会自动执行外部命令。","独立评审")
        move(p,"external")


def online(p, role):
    return p["nodes"][role]=="hub" or p["online"]


def lab_vote(p, role):
    base, a = p["base"], p["alpha"]
    worst = max(base["areas"],key=lambda r:r["rmse"])
    if role=="dev":
        return "支持", (f"{worst['name']} 的 RMSE 最高，达到 {worst['rmse']:.3f}。"
                       f"该区训练残差均值为 {worst['bias']:+.3f}。建议只校准区域偏差，系数取 {a:g}。")
    if role=="critic":
        tag = "保留意见" if a > .6 else "支持"
        return tag, (f"{worst['name']} 的偏差估计基于 {worst['train']} 条训练记录。"
                     +("建议把系数降到 0.6，减小过度校正的风险。" if tag!="支持" else "保留部分偏差有助于控制过度校正风险。")
                     +"需要保留每个区域的结果。")
    return "支持", (f"已用 {base['count']} 条验证记录复算基线，RMSE 为 {base['rmse']:.3f}。"
                   "校准量只从训练列估计。可批准一次固定系数验证，不追加搜索。")


def review_ready(p):
    if len(p["votes"]) != 3:
        return
    if any(v["stance"]=="阻断" for v in p["votes"].values()) or sum(v["stance"]=="支持" for v in p["votes"].values())<2:
        move(p,"revise")
        post(p,"pi","评审存在阻断项或支持不足，请修改本轮提案后重新评审。","需要修改")
        return
    move(p,"review")
    message = ("只提交一个方案，固定系数为 "+str(p["alpha"])+"，逐区报告误差。"
               if p["base"] else "评审已完成。请结合全部意见审核唯一提案。")
    if any(v["stance"]=="保留意见" for v in p["votes"].values()):
        message += "有保留意见，请一并裁决。"
    post(p,"pi",message+"审批前不会启动实验。","待审批")
    log(p,f"提交唯一提案 R{p['draft']:02d}")


def advance(p, force=False):
    if p["paused"] or (not force and time.time()<p["due"]):
        return False
    if p["stage"]=="discuss":
        todo = [r for r in REVIEWERS if r not in p["votes"]]
        if not todo:
            review_ready(p)
        else:
            role = next((r for r in todo if online(p,r)),None)
            if not role:
                return False
            stance, message = lab_vote(p,role)
            vote(p,role,stance,message)
    elif p["stage"]=="run":
        require(p["approved"] and p["approved"]["alpha"]==p["alpha"], "未找到匹配的批准记录。")
        if p["step"]==0:
            log(p,"冻结原模型预测、区域与拆分。只用 train 计算各区偏差。")
            post(p,"dev",f"开始 R{p['draft']:02d}，校准系数固定为 {p['alpha']:g}。")
        elif p["step"]==1:
            p["result"]=measure(p["data"],p["alpha"])
            log(p,"应用校准 · RMSE %.6f · 待独立复核"%p["result"]["rmse"])
            post(p,"dev",f"计算完成，验证集 RMSE 为 {p['result']['rmse']:.4f}，已提交复核。","待复核")
        else:
            if not online(p,"check"):
                return False
            result=p["result"]
            passed=verify(p["data"],result)
            met=result["rmse"]<=float(p["brief"]["target"])
            p["reason"]=("独立复算未通过，停止。" if not passed else
                         "达到锁定目标，停止探索。" if met else "未达到目标，已用完本轮唯一实验许可。")
            p["verified"]=passed
            log(p,p["reason"])
            post(p,"check",p["reason"]+f" 基线 {p['base']['rmse']:.4f} → 本次 {result['rmse']:.4f}。",
                 "复核通过" if passed else "复核失败")
            move(p,"final")
            post(p,"pi","本轮已停止，请审核结果和逐区变化。不会自动追加实验。","等待终审")
            return True
        p["step"]+=1
    else:
        return False
    p["due"]=time.time()+1.55
    return True


def vote(p,role,stance,text):
    require(role in REVIEWERS and role not in p["votes"] and online(p,role),"评审角色不可用或已经提交。")
    require(stance in ("支持","保留意见","阻断"),"请给出明确意见。")
    p["votes"][role]=dict(stance=stance,text=text)
    if p["stage"]=="external":
        if len(p["votes"])==len(REVIEWERS):
            for member in REVIEWERS:
                v=p["votes"][member]
                post(p,member,v["text"],v["stance"])
        else:
            post(p,role,"已收录本轮意见，等待所有评审完成。","独立评审")
    else:
        post(p,role,text,stance)


def packet(p,role):
    require(role in REVIEWERS,"评审角色不存在。")
    b=p["brief"]
    return ("你担任"+ROLES[role][1]+"。仅审查，不执行实验。独立给出支持、保留意见或阻断及证据。\n"
            + REVIEW_FOCUS[role]+" 不增加实验范围，不代写论文，不预设研究结论。\n"
            + "\n".join(k+"："+str(b[v]) for k,v in [("课题","topic"),("现状","method"),("边界","scope"),
              ("基线","baseline"),("目标","target"),("停止","stop")])
            + "\n唯一提案："+p["idea"]
            + ("\n修订说明："+p["remarks"][-1] if p["remarks"] else ""))


def answer(p,role,text):
    b=p["brief"]
    base, result = p["base"], p["result"]
    if any(term in text for term in ("边界","限制","范围","禁止")):
        return b["scope"]
    if "停止" in text or "目标" in text:
        return b["topic"]+"。指标要求为 "+b["target"]+"。停止条件为 "+b["stop"]
    if "基线" in text or "分区" in text:
        if not base:
            return b["baseline"]
        return (f"整体基线 RMSE 为 {base['rmse']:.4f}。按区域分别为 "+
                "、".join(f"{r['name']} {r['rmse']:.4f}" for r in base["areas"])+"。")
    if any(term in text for term in ("批准","同意执行","开始实验")):
        return "聊天发言不作为授权。请到审批中心查看当前版本并决定是否批准。"
    if "分工" in text or "谁负责" in text:
        return "Scout 维护范围，Patch 负责实现，Maple 质疑方法，Iris 负责复核。实验由你决定是否启动。"
    if base and ("公式" in text or "怎么算" in text or "如何计算" in text):
        return (f"校准预测 = 原预测 + {p['alpha']:g} × 该区域训练残差均值。"
                "训练残差是观测值减原预测。验证集只用于计算校准前后的均方根误差。")
    if result:
        if role=="critic":
            changed = [b["name"] for a,b in zip(base["areas"],result["areas"]) if b["rmse"]>a["rmse"]]
            return ("误差上升的区域有 "+"、".join(changed)+"。" if changed else "各区域误差均未升高。")+"单次验证不能推断其他数据集的表现。"
        return f"验证集 RMSE 为 {result['rmse']:.4f}。"+(p["reason"] or "正在等待复核。")
    if p["stage"]=="external":
        return "已收集 "+str(len(p["votes"]))+" / 3 份意见。独立评审完成前不展示其他人的判断。"
    if role in p["votes"]:
        return p["votes"][role]["text"]
    if any(term in text for term in ("为什么","保留","意见","风险","反对","质疑")):
        return p["votes"].get("critic",{}).get("text","尚未收到方法评审的意见。")
    if "提案" in text or "方法" in text:
        return p["idea"]+(f"，系数 {p['alpha']:g}。" if base else "")
    return "当前阶段为「"+STATES[p["stage"]]+"」。我能查询基线、提案、风险、目标和分工。你的补充会保留在本轮项目记忆中。"


def act(p,action,arg):
    stage=p["stage"]
    require(action in ("say","pause","peer","place") or not p["paused"],"协作已暂停，请先继续。")
    if action=="say":
        text=clean(arg.get("text"))
        post(p,"me",text)
        names=[k for k,(n,_) in ROLES.items() if "@"+n.lower() in text.lower()]
        if "@pi" in text.lower() and "pi" not in names:
            names.append("pi")
        if "@all" in text.lower():
            names=list(ROLES)
        for role in names or ["pi"]:
            if online(p,role) and not p["paused"]:
                post(p,role,answer(p,role,text),"记录查询")
        if any(not online(p,r) for r in names):
            post(p,"pi","被点名的成员暂时离线。消息已保留在本轮讨论。")
    elif action=="pause":
        require(stage!="done","已结束。")
        require(isinstance(arg.get("paused"),bool),"请指定是否暂停。")
        if p["paused"]==arg["paused"]:
            return
        p["paused"]=arg["paused"]
        log(p,"暂停协作" if p["paused"] else "恢复协作")
    elif action=="peer":
        require(isinstance(arg.get("online"),bool),"请指定节点状态。")
        if p["online"]==arg["online"]:
            return
        p["online"]=arg["online"]
        log(p,"模拟个人节点已同步当前版本" if p["online"] else "模拟个人节点离线")
    elif action=="place":
        role=arg.get("role")
        require(role in ROLES and arg.get("node") in ("hub","peer"),"节点配置无效。")
        require(role in ("critic","check") or arg["node"]=="hub","PI 和实现角色由模拟服务器承担。")
        require(not p["version"],"团队分工在任务书锁定前选择。")
        model=clean(arg.get("model",p["preferences"][role]["model"]),64)
        effort=arg.get("effort",p["preferences"][role]["effort"])
        levels=("可用最高档","Max") if role in ("pi","check") else ("可用最高档","Max","Extra High","High","标准")
        require(effort in levels,"PI 与独立核验须采用最高推理档位。")
        p["preferences"][role]=dict(model=model,effort=effort)
        p["nodes"][role]=arg["node"]
    elif action=="edit" and stage=="draft":
        require(arg.get("kind")==p["brief"]["kind"],"项目类型不匹配。")
        updates=project(arg)
        for k in ("brief","idea","alpha"):
            if k in updates:
                p[k]=updates[k]
        if arg.get("csv"):
            p["data"],p["source"]=updates["data"],updates["source"]
        move(p,"draft")
        post(p,"pi","已更新草案，请核对后再锁定。","草案更新")
    elif action=="lock" and stage=="draft":
        lock(p)
    elif action=="vote" and stage=="external":
        vote(p,arg.get("role"),arg.get("stance"),clean(arg.get("text")))
        review_ready(p)
    elif action=="approve" and stage=="review":
        require(len(p["votes"])==3 and not p["approved"],"还缺评审或已获批准。")
        require(all(online(p,r) for r in REVIEWERS),"评审节点已离线，请恢复后再批准。")
        p["approved"]=dict(id=unique(),draft=p["draft"],alpha=p.get("alpha"),time=time.time(),idea=p["idea"])
        p["version"]=2
        move(p,"run" if p["base"] else "report")
        post(p,"me",f"批准 R{p['draft']:02d}，仅允许这一次实验。","批准")
        log(p,"人工批准补充版本 v1.1 · "+p["approved"]["id"])
    elif action=="revise" and stage in ("review","revise","external"):
        memo=clean(arg.get("text"),800)
        p["history"].append(dict(draft=p["draft"],idea=p["idea"],alpha=p.get("alpha"),votes=p["votes"]))
        if p["base"]:
            alpha=number(arg.get("alpha"),.01,1)
            require(alpha!=p["alpha"],"请为重新评审选择不同的系数。")
            p["alpha"]=alpha
        else:
            p["idea"]=clean(arg.get("idea"),800)
        p["draft"]+=1
        p["remarks"].append(memo)
        p["votes"]={}
        post(p,"me",memo,"要求修改")
        log(p,f"原提案作废，重新评审 R{p['draft']:02d}")
        move(p,"discuss" if p["base"] else "external")
    elif action=="report" and stage=="report":
        p["report"]=clean(arg.get("text"))
        p["reason"]="已提交一次实验的外部记录，尚未经程序核验。"
        post(p,"me",p["report"],"手动记录")
        log(p,p["reason"])
        move(p,"final")
    elif action=="finish" and stage in ("review","revise","external","draft","final"):
        accepted=stage=="final" and arg.get("accept") is True
        require(not accepted or p.get("verified") is not False,"复核失败，不能采纳。")
        msg="审核完成，采纳结果。" if accepted else "研究者结束本轮，未追加实验。"
        post(p,"me",msg,"已结束")
        log(p,msg)
        p["reason"]=(p["reason"]+" "+msg).strip()
        move(p,"done")
    else:
        raise ValueError("此操作与当前阶段不符，请刷新。")
