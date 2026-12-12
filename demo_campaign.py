"""演示：开放日营销闭环 —— 建活动 → 报名 → 发券(L3) → 线索跟进。

直接调用原子应用（编排层 agent_demo 同款契约），打印每步结果。
"""

import random

from atoms import list_atoms, run_atom

random.seed(7)
SURNAMES = "王李张刘陈杨黄赵吴周徐孙胡朱高林何郭马罗"
GIVEN = ["建国", "秀英", "志强", "玉兰", "国强", "春梅", "海涛", "桂英", "文斌", "淑珍"]
SOURCES = ["开放日", "体验券", "公众号", "美团团购", "抖音", "转介绍"]
INTENTS = ["双人间入住", "短期托养", "日间照料", "康复护理", "失智照护", "单人间入住"]
STAGES = ["new", "new", "contacted", "visited", "evaluating"]


def show(title, result):
    print(f"\n== {title} ==")
    if result["ok"]:
        print(result["data"])
    else:
        print("ERROR", result["error"])


def main():
    print(f"原子应用总数：{len(list_atoms())}")

    # 1. 建活动
    r = run_atom("activity.create", title="机构开放日（12月场）", theme="开放日",
                 start_in_days=7, capacity=40)
    show("activity.create", r)
    aid = r["data"]["activity_id"]

    # 2. 模拟 12 组家庭报名（含 1 次重复报名验证幂等）
    for i in range(12):
        run_atom("activity.signup", activity_id=aid,
                  name=random.choice(SURNAMES) + random.choice(GIVEN),
                  phone=f"1380000{i:04d}", party_size=random.randint(1, 3))
    dup = run_atom("activity.signup", activity_id=aid, name="重复报名",
                   phone="13800000000", party_size=2)
    show("重复报名（幂等）", dup)
    show("activity.signups.query", run_atom("activity.signups.query", activity_id=aid))

    # 3. 向家属人群发体验券（L3 动作，演示直接执行；编排层会先 interrupt 确认）
    show("coupon.issue → 家属人群（日间照料体验券抵扣）",
         run_atom("coupon.issue", coupon_id=9302, segment="family", limit=50))
    show("coupon.stats.query", run_atom("coupon.stats.query"))

    # 4. 线索：建 30 条多渠道线索并推进阶段
    lead_ids = []
    for i in range(30):
        r = run_atom("lead.create",
                     name=random.choice(SURNAMES) + random.choice(GIVEN),
                     phone=f"1370000{i:04d}", source=random.choice(SOURCES),
                     intent=random.choice(INTENTS))
        if r["ok"] and "lead_id" in r["data"]:
            lead_ids.append(r["data"]["lead_id"])
    for lid in lead_ids:
        run_atom("lead.update_stage", lead_id=lid, stage=random.choice(STAGES))
    q = run_atom("lead.query", limit=5)
    show("lead.query（漏斗）", {"ok": True, "data": q["data"]["funnel"]})

    # 5. 为新线索生成跟进话术
    new_leads = run_atom("lead.query", stage="new", limit=50)["data"]["items"]
    f = run_atom("lead.followup.generate", leads=new_leads)
    print(f"\n== lead.followup.generate ==\n生成 {f['data']['count']} 条跟进话术，样例：")
    if f["data"]["items"]:
        print(f["data"]["items"][0]["script"])


if __name__ == "__main__":
    main()
