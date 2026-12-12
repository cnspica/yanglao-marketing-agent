"""阶段1演示：LangGraph 编排原子应用（真实 CRMEB 数据）。

场景一 fee_reminder：查未缴名单 → 生成催缴话术 → L3 人工确认 → （模拟）发送
场景二 weekly_package：经营汇总 + 服务目录 → 一周营销内容包 → L3 确认 → 落盘

用法：
  python agent_demo.py start fee_reminder
  python agent_demo.py approve        # 确认执行
  python agent_demo.py reject         # 驳回
  python agent_demo.py start weekly_package
检查点续跑：start 与 approve 可在不同进程执行（SQLite checkpoint）。
"""

import json
import os
import sys
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, StateGraph
from langgraph.types import Command, interrupt

from atoms import list_atoms, run_atom

DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checkpoints.db")
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")
THREAD = {"configurable": {"thread_id": "stage1-demo"}}


class State(TypedDict, total=False):
    goal: str
    plan: list
    atom_results: dict
    approval: dict
    final: str


def plan_node(state: State):
    goal = state["goal"]
    if goal == "fee_reminder":
        plan = ["data.unpaid_fees.query", "content.fee_reminder.generate",
                "APPROVAL_L3", "send.messages"]
    else:
        plan = ["data.dashboard.summary", "data.service_catalog.query",
                "content.weekly_package.generate", "APPROVAL_L3", "save.package"]
    print(f"[plan] 目标={goal} 步骤={plan}")
    return {"plan": plan, "atom_results": {}}


def execute_node(state: State):
    results = {}
    if state["goal"] == "fee_reminder":
        r = run_atom("data.unpaid_fees.query", limit=50)
        results["unpaid"] = r
        print(f"[atom] 未缴名单：{r['data']['count']} 人，"
              f"合计 ¥{r['data']['total_amount']:.0f}")
        r2 = run_atom("content.fee_reminder.generate",
                      unpaid_items=r["data"]["items"])
        results["reminders"] = r2
        print(f"[atom] 催缴话术草稿：{r2['data']['count']} 条")
        print("[样例]", r2["data"]["items"][0]["message"])
    else:
        r = run_atom("data.dashboard.summary")
        results["dashboard"] = r
        d = r["data"]
        print(f"[atom] 经营汇总：入住 {d['residents']}/{d['beds']} "
              f"（{d['occupancy_rate']:.0%}），本月月费实收 ¥{d['monthly_fee_paid']:.0f}，"
              f"未缴 {d['monthly_fee_unpaid_count']} 笔")
        r2 = run_atom("content.weekly_package.generate", theme="机构开放日")
        results["package"] = r2
        p = r2["data"]
        print(f"[atom] 内容包：热文{len(p['articles'])} 海报{len(p['posters'])} "
              f"脚本{len(p['scripts'])} 文案{len(p['copies'])}")
    return {"atom_results": results}


def approval_node(state: State):
    if state["goal"] == "fee_reminder":
        n = state["atom_results"]["reminders"]["data"]["count"]
        action = f"向 {n} 位家属发送催缴消息（企微/短信）"
    else:
        action = "将一周营销内容包交付运营排期发布"
    decision = interrupt({"risk_level": "L3", "action": action,
                          "question": "确认执行？approve / reject"})
    return {"approval": {"action": action, "decision": decision}}


def finalize_node(state: State):
    decision = state["approval"]["decision"]
    if decision != "approve":
        print("[final] 已驳回，不执行发送/交付。草稿保留待修改。")
        return {"final": "rejected"}
    os.makedirs(OUT_DIR, exist_ok=True)
    if state["goal"] == "fee_reminder":
        items = state["atom_results"]["reminders"]["data"]["items"]
        path = os.path.join(OUT_DIR, "fee_reminder_messages.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, indent=2)
        print(f"[final] 已确认。{len(items)} 条催缴消息写入 {path}"
              "（真实发送接 OpenSCRM 企微/短信通道）")
        return {"final": f"sent_queue:{path}"}
    pkg = state["atom_results"]["package"]["data"]
    path = os.path.join(OUT_DIR, "weekly_content_package.md")
    lines = [f"# 一周营销内容包（主题：{pkg['theme']}）", "", "## 热文"]
    lines += [f"- 《{a['title']}》大纲：{'、'.join(a['outline'])}；CTA：{a['cta']}"
              for a in pkg["articles"]]
    lines += ["", "## 海报"] + [f"- [{p['template']}] {p['headline']}｜{p['sub']}"
                                 for p in pkg["posters"]]
    lines += ["", "## 短视频脚本"] + [
        f"- {s['title']}（{s['duration_s']}s）：{' → '.join(s['shots'])}"
        for s in pkg["scripts"]]
    lines += ["", "## 朋友圈文案"] + [f"- {c}" for c in pkg["copies"]]
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"[final] 已确认。内容包写入 {path}")
    return {"final": f"package:{path}"}


def build_graph(checkpointer):
    g = StateGraph(State)
    g.add_node("plan", plan_node)
    g.add_node("execute", execute_node)
    g.add_node("approval", approval_node)
    g.add_node("finalize", finalize_node)
    g.set_entry_point("plan")
    g.add_edge("plan", "execute")
    g.add_edge("execute", "approval")
    g.add_edge("approval", "finalize")
    g.add_edge("finalize", END)
    return g.compile(checkpointer=checkpointer)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "list":
        print(json.dumps(list_atoms(), ensure_ascii=False, indent=2))
        return
    with SqliteSaver.from_conn_string(DB_PATH) as saver:
        graph = build_graph(saver)
        if cmd == "start":
            goal = sys.argv[2] if len(sys.argv) > 2 else "fee_reminder"
            result = graph.invoke({"goal": goal}, THREAD)
            if "__interrupt__" in result:
                info = result["__interrupt__"][0].value
                print(f"[L3 待确认] {info['action']}")
                print("运行 approve 确认 / reject 驳回（可跨进程续跑）")
        elif cmd in ("approve", "reject"):
            result = graph.invoke(Command(resume=cmd), THREAD)
            print("[done]", result.get("final"))


if __name__ == "__main__":
    main()
