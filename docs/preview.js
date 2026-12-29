"use strict"

// This page is a self-contained walkthrough. The only data comes from these examples.
const el = id => document.getElementById(id)
const participants = {
  codex: ["Codex", "研究主持", 72, "C"],
  claude: ["Claude", "方法质疑", 84, "✳"],
  gemini: ["Gemini", "对照评审", 93, "✦"],
  me: ["你", "研究者", 0, "你"]
}
const discussion = [
  ["codex", "首轮观点", "三次误差相加得到 3，平均误差是 +1。就这三个样本看，预测值平均偏高 1 个单位。"],
  ["claude", "首轮观点", "第三个样本误差为 0，它就足以推翻“每次都高估”。平均偏差和每一次预测需要分开说。"],
  ["gemini", "首轮观点", "如果三个样本来自同一地点，换一个地点可能会得到不同的误差。还需要知道它们来自哪里。"],
  ["claude", "回应分歧", "同意 Codex 的计算。建议把结论的范围写进第一句话，以免有人把样本均值理解成长期规律。"],
  ["gemini", "回应分歧", "补充 Claude 的反例。即使三次都高估，也只能描述已观测的三个样本。"],
  ["codex", "主持汇总", "这三个样本的平均误差为 +1，其中一次预测准确。现有证据无法证明模型总会高估，也无法推断其他地区的表现。"]
]
const followUp = [
  ["codex", "首轮观点", "先把需要推广到的地区列成清单，再核对现有观测覆盖了哪些地点和季节。"],
  ["claude", "首轮观点", "避免把同一地点的多次测量当成多个独立地点。这会夸大抽样覆盖范围。"],
  ["gemini", "首轮观点", "按地区和季节分层选点，保留一组从未参加训练的地点做检验。"],
  ["claude", "回应分歧", "同意 Gemini 留出完整地点。还要分别报告每个地区的样本量，防止大地区掩盖小地区的偏差。"],
  ["gemini", "回应分歧", "建议同时报告各地区的平均误差与不确定性，保留误差为零和负值的样本。"],
  ["codex", "主持汇总", "保留样本平均误差 +1 的结论。按地区和季节分层抽样，用完整留出的地点验证，分区报告样本量、平均误差和不确定性。"]
]
const prompt = ["me", "提出问题", "下图是三次预测值减去实测值的误差。能否据此判断模型总会高估？"]
let messages, sequence, count, state, timer, panel, filter

function node(tag, text = "", className = "") {
  const element = document.createElement(tag)
  element.className = className
  element.textContent = text
  return element
}

function action(key, text, kind = "") {
  const button = node("button", text, kind)
  button.dataset.action = key
  return button
}

function avatar(id) {
  return node("span", participants[id][3], "avatar " + id)
}

function updateDevice() {
  const mobile = location.hash === "#mobile"
  document.body.classList.toggle("phone", mobile)
  for (const name of ["mobile", "desktop"]) {
    el(name).setAttribute("aria-current", String(name === (mobile ? "mobile" : "desktop")))
  }
  showPanel("chat")
  scrollToLatest()
}

function scrollToLatest() {
  el("feed").scrollTop = el("feed").scrollHeight
}

function showPanel(name) {
  panel = name
  el("desk").dataset.panel = name
  document.querySelectorAll("[data-view]").forEach(button => {
    button.setAttribute("aria-pressed", String(button.dataset.view === name))
  })
  if (name === "chat") scrollToLatest()
}

function sample() {
  const figure = node("figure")
  figure.append(node("figcaption", "预测误差 · 3 个样本"))
  for (const [label, value] of [["样本 A", 1], ["样本 B", 2], ["样本 C", 0]]) {
    const row = node("div")
    row.append(node("span", label), node("i", "", "value" + value), node("b", value ? "+" + value : "0"))
    figure.append(row)
  }
  return figure
}

function post([id, stage, text]) {
  const item = node("article")
  const heading = node("div", "", "byline")
  heading.append(avatar(id), node("strong", participants[id][0]), node("span", stage))
  item.append(heading, node("p", text))
  if (stage === "提出问题") item.append(sample())
  if (stage === "主持汇总") item.classList.add("summary")
  return item
}

function renderFeed() {
  const records = messages.filter(row => !filter || row[0] === filter)
  const feed = el("feed")
  feed.replaceChildren(...records.map(post))
  if (!records.length) feed.append(node("p", "这位成员尚未发言。开始讨论后可以在此查看。", "note"))
  el("thread").textContent = filter ? participants[filter][0] + " 的发言" : "群聊"
  el("clearFilter").hidden = !filter
  scrollToLatest()
}

function members() {
  const people = el("people")
  people.replaceChildren()
  for (const id of ["codex", "claude", "gemini"]) {
    const [name, role, quota] = participants[id]
    const button = action("member", "", "person")
    button.dataset.id = id
    button.setAttribute("aria-pressed", String(filter === id))
    const info = node("span")
    const progress = node("progress")
    progress.max = 100
    progress.value = quota
    progress.setAttribute("aria-label", "模拟剩余额度")
    info.append(node("strong", name), node("small", role), progress, node("small", "剩余 " + quota + "%"))
    button.append(avatar(id), info)
    people.append(button)
  }
}

function render() {
  const active = state === "running" || state === "paused"
  const phase = state === "idle" ? 0 : count < 3 ? 1 : count < 5 ? 2 : count < 6 ? 3 : 4
  el("badge").textContent = state === "review" ? " 1" : ""
  el("progress").textContent = {idle:"等待开始", running:"讨论中", paused:"已暂停", review:"待审核", accepted:"已采纳"}[state] +
    (active ? " · " + count + "/6" : "")
  const steps = ["提出问题", "独立发言", "回应分歧", "主持汇总", "研究者审核"]
  el("steps").replaceChildren(...steps.map((label, i) => {
    const done = i < phase || state === "accepted"
    const step = node("li", label, done ? "done" : i === phase ? "now" : "")
    step.prepend(node("span", done ? "✓" : String(i + 1)))
    return step
  }))
  const controls = el("actions")
  const review = el("decision")
  controls.replaceChildren()
  review.replaceChildren()
  if (state === "idle") {
    controls.append(node("span", "让三位成员各自判断，再互相质疑。"), action("start", "开始讨论 →", "primary"))
  } else if (active) {
    controls.append(action("toggle", state === "paused" ? "继续讨论" : "暂停"))
    if (sequence === discussion) controls.append(action("revise", "打断并追问抽样", "primary"))
  } else if (state === "review") {
    controls.append(action("review", "查看并审核 →", "primary"))
  } else {
    controls.append(node("strong", "已采纳本轮建议", "success"), action("reset", "再次体验"))
  }
  if (phase < 4) {
    review.append(node("p", "主持人整理完分歧后，你可以采纳结论或要求团队补充抽样方案。", "note"))
    if (panel === "review") review.append(action("back", "返回讨论"))
  } else {
    review.append(node("p", sequence.at(-1)[2]))
    if (state === "accepted") {
      review.append(node("strong", "✓ 已采纳 · 仅本页有效", "success"), action("reset", "重新演示"))
    } else {
      review.append(action("accept", "采纳结论", "primary"))
      if (sequence === discussion) review.append(action("revise", "要求补充抽样方案"))
    }
  }
}

function advance() {
  if (state !== "running") return
  const row = sequence[count++]
  messages.push(row)
  if (!filter || filter === row[0]) renderFeed()
  if (count === sequence.length) state = "review"
  else timer = setTimeout(advance, 1900)
  render()
}

function begin(revise = false) {
  clearTimeout(timer)
  count = 0
  filter = ""
  sequence = revise ? followUp : discussion
  if (revise) messages.push(["me", state === "review" ? "退回修订" : "打断并追问", "想推广到新地区，还要如何抽样和验证？"])
  state = "running"
  showPanel("chat")
  members()
  advance()
}

function reset() {
  clearTimeout(timer)
  messages = [prompt]
  count = 0
  state = "idle"
  sequence = discussion
  filter = ""
  showPanel("chat")
  members()
  renderFeed()
  render()
}

el("desk").addEventListener("click", event => {
  const button = event.target.closest("button")
  if (!button) return
  if (button.dataset.view) {
    showPanel(button.dataset.view)
    render()
    return
  }
  switch (button.dataset.action) {
    case "reset": return reset()
    case "start": return begin()
    case "revise": return begin(true)
    case "member":
    case "clear":
      filter = button.dataset.id === filter ? "" : button.dataset.id || ""
      members()
      showPanel("chat")
      renderFeed()
      break
    case "toggle":
      clearTimeout(timer)
      state = state === "paused" ? "running" : "paused"
      if (state === "running") timer = setTimeout(advance, 500)
      break
    case "review": showPanel("review"); break
    case "back": showPanel("chat"); break
    case "accept":
      state = "accepted"
      filter = ""
      messages.push(["me", "审核通过", "采纳本轮结论，保留证据边界。"])
      showPanel("chat")
      renderFeed()
      members()
      break
  }
  render()
})

window.addEventListener("hashchange", updateDevice)
reset()
updateDevice()
