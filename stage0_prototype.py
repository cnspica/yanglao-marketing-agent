"""阶段 0 技术验证原型：LangGraph 状态图 + 人工确认中断 + 检查点续跑。

验证目标（对应方案阶段 0 验收）：
1. 状态图编排：规划 -> 原子应用生成内容 -> 人工确认（interrupt）-> 原子应用发布
2. 人工确认：高风险动作（发布）执行前暂停，等待人工批准/驳回
3. 检查点续跑：进程退出后，新进程从检查点恢复并继续（重启可恢复）

原子应用以契约函数形式注册为工具节点：单一职责、输入/输出 schema、
幂等键、风险等级。真实实现将替换为 MCP 工具，本原型用本地 mock。
"""

import hashlib
import json
import sqlite3
import sys
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

DB_PATH = "checkpoints.db"


# ---------- 原子应用（mock）：契约 = 标识/版本/风险等级/幂等 ----------
def atom_content_package_generate(params: dict) -> dict:
    """content.package.generate v0.1，风险 L1（只生成草稿，无副作用）。"""
    institution = params["institution"]
    theme = params["theme"]
    items = [
        {"type": "poster", "title": f"{institution}·{theme}主题海报"},
        {"type": "article", "title": f"{theme}：给长辈的一封信"},
        {"type": "moments", "title": f"朋友圈文案×3（{theme}）"},
        {"type": "short_video_script", "title": f"短视频脚本（{theme}，30秒）"},
    ]
    digest = hashlib.sha256(
        json.dumps(params, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()[:12]
    return {"package_id": f"pkg-{digest}", "items": items, "status": "draft"}


def atom_content_publish(params: dict) -> dict:
    """content.publish v0.1，风险 L3（对外发布，强制人工确认）。"""
    return {
        "package_id": params["package_id"],
        "channels": params["channels"],
        "status": "published",
    }


ATOMS = {
    "content.package.generate": {"risk": "L1", "fn": atom_content_package_generate},
    "content.publish": {"risk": "L3", "fn": atom_content_publish},
}


# ---------- 状态 schema ----------
class AgentState(TypedDict):
    goal: str
    institution: str
    theme: str
    plan: list
    atom_results: dict
    approval: dict
    status: str


# ---------- 图节点 ----------
def node_plan(state: AgentState) -> dict:
    plan = [
        {"step": 1, "atom": "content.package.generate", "desc": "生成一周营销内容包草稿"},
        {"step": 2, "atom": "content.publish", "desc": "发布到公众号+朋友圈（需人工确认）"},
    ]
    print(f"[plan] 目标={state['goal']} 机构={state['institution']} 主题={state['theme']}")
    for p in plan:
        print(f"[plan]   步骤{p['step']}: {p['atom']} - {p['desc']}")
    return {"plan": plan, "status": "planned"}


def node_generate(state: AgentState) -> dict:
    result = ATOMS["content.package.generate"]["fn"](
        {"institution": state["institution"], "theme": state["theme"]}
    )
    print(f"[atom] content.package.generate -> {result['package_id']} "
          f"({len(result['items'])} 件草稿)")
    for it in result["items"]:
        print(f"[atom]   - {it['type']}: {it['title']}")
    return {"atom_results": {"content.package.generate": result},
            "status": "awaiting_approval"}


def node_approval(state: AgentState) -> dict:
    pkg = state["atom_results"]["content.package.generate"]
    decision = interrupt({
        "type": "approval_request",
        "atom": "content.publish",
        "risk": "L3",
        "summary": f"发布内容包 {pkg['package_id']} 到公众号+朋友圈",
        "items": pkg["items"],
    })
    print(f"[approval] 人工决策: {decision}")
    return {"approval": decision,
            "status": "approved" if decision.get("approved") else "rejected"}


def node_publish(state: AgentState) -> dict:
    pkg = state["atom_results"]["content.package.generate"]
    result = ATOMS["content.publish"]["fn"](
        {"package_id": pkg["package_id"], "channels": ["wechat_official", "moments"]}
    )
    print(f"[atom] content.publish -> {result['status']} 渠道={result['channels']}")
    results = dict(state["atom_results"])
    results["content.publish"] = result
    return {"atom_results": results, "status": "done"}


def route_after_approval(state: AgentState) -> str:
    return "publish" if state["status"] == "approved" else END


def build_graph():
    g = StateGraph(AgentState)
    g.add_node("plan", node_plan)
    g.add_node("generate", node_generate)
    g.add_node("approval", node_approval)
    g.add_node("publish", node_publish)
    g.add_edge(START, "plan")
    g.add_edge("plan", "generate")
    g.add_edge("generate", "approval")
    g.add_conditional_edges("approval", route_after_approval,
                            {"publish": "publish", END: END})
    g.add_edge("publish", END)
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    return g.compile(checkpointer=SqliteSaver(conn))


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "start"
    thread = {"configurable": {"thread_id": "demo-weekly-package-001"}}
    graph = build_graph()

    if mode == "start":
        result = graph.invoke(
            {
                "goal": "一周营销内容包",
                "institution": "南山养老中心",
                "theme": "重阳敬老",
                "plan": [],
                "atom_results": {},
                "approval": {},
                "status": "init",
            },
            thread,
        )
        interrupts = result.get("__interrupt__", [])
        if interrupts:
            req = interrupts[0].value
            print(f"[interrupt] 图已暂停，等待人工确认: {req['summary']}（风险 {req['risk']}）")
            print("[interrupt] 状态已写入检查点，进程可安全退出。")
        else:
            print(f"[done] 状态={result['status']}")

    elif mode in ("approve", "reject"):
        snapshot = graph.get_state(thread)
        print(f"[resume] 从检查点恢复，当前节点={snapshot.next} 状态={snapshot.values['status']}")
        decision = {"approved": mode == "approve",
                    "by": "operator", "note": "内容无误，发布" if mode == "approve" else "文案需修改"}
        result = graph.invoke(Command(resume=decision), thread)
        print(f"[done] 最终状态={result['status']}")
        print(f"[done] 原子应用结果: {json.dumps(result['atom_results'], ensure_ascii=False)}")


if __name__ == "__main__":
    main()
