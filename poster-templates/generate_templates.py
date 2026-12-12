"""生成养老场景海报模板（vue-fabric-editor / fabric.js JSON 格式）。

设计原则（适老化）：大字号、高对比、暖色调、信息层级少而清晰，
机构名/时间/地点/电话为可替换占位文本，运营人员改字即可出图。
画布 750x1000（3:4，朋友圈/公众号通用）。
"""

import json
import os

W, H = 750, 1000


def rect(left, top, width, height, fill, rx=0, id=None):
    o = {"type": "rect", "left": left, "top": top, "width": width,
         "height": height, "fill": fill, "rx": rx, "ry": rx,
         "selectable": True, "evented": True}
    if id:
        o["id"] = id
    return o


def text(content, left, top, width, size, fill, bold=False, align="center"):
    return {"type": "textbox", "text": content, "left": left, "top": top,
            "width": width, "fontSize": size, "fill": fill,
            "fontFamily": "sans-serif",
            "fontWeight": "bold" if bold else "normal",
            "textAlign": align, "lineHeight": 1.3,
            "selectable": True, "evented": True}


def template(bg, accent, kicker, title, subtitle, lines, footer):
    objects = [
        rect(0, 0, W, H, bg, id="workspace"),
        rect(0, 0, W, 18, accent),
        text(kicker, 75, 90, 600, 34, accent, bold=True),
        text(title, 55, 170, 640, 92, "#333333", bold=True),
        rect(300, 330, 150, 8, accent, rx=4),
        text(subtitle, 75, 380, 600, 40, "#555555"),
    ]
    y = 500
    for line in lines:
        objects.append(text(line, 95, y, 560, 38, "#444444"))
        y += 72
    objects += [
        rect(225, 800, 300, 300 - 180, "#ffffff", rx=16),
        text("扫码报名", 225, 830, 300, 36, accent, bold=True),
        text(footer, 75, 950, 600, 30, "#888888"),
    ]
    return {"version": "5.3.0", "objects": objects}


TEMPLATES = [
    {
        "id": "yanglao-chongyang",
        "name": "重阳敬老活动",
        "category": "节日活动",
        "data": template(
            "#FFF8EE", "#C0392B", "重阳节 · 敬老月",
            "九九重阳\n敬老爱老", "文艺演出 · 健康义诊 · 免费理发",
            ["时间：10月11日 上午9:00", "地点：南山养老中心大厅",
             "电话：400-000-0000"],
            "南山养老中心 邀您共度重阳",
        ),
    },
    {
        "id": "yanglao-open-day",
        "name": "机构开放日",
        "category": "获客引流",
        "data": template(
            "#F2F8F2", "#2E7D52", "机构开放日",
            "走进南山\n亲身体验", "参观样板间 · 试吃营养餐 · 护理咨询",
            ["时间：每周六 上午10:00", "地点：南山养老中心",
             "预约电话：400-000-0000"],
            "名额有限，请提前预约",
        ),
    },
    {
        "id": "yanglao-health-talk",
        "name": "健康讲座",
        "category": "健康科普",
        "data": template(
            "#EEF4FB", "#2C5F8A", "健康大讲堂",
            "秋冬防跌倒\n专家讲座", "市人民医院骨科主任 主讲",
            ["时间：11月16日 下午2:30", "地点：社区活动中心二楼",
             "报名电话：400-000-0000"],
            "免费参加，家属可陪同",
        ),
    },
]


def main():
    out = os.path.dirname(os.path.abspath(__file__))
    manifest = []
    for t in TEMPLATES:
        path = os.path.join(out, f"{t['id']}.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(t["data"], f, ensure_ascii=False, indent=2)
        manifest.append({"id": t["id"], "name": t["name"],
                         "category": t["category"], "file": f"{t['id']}.json",
                         "width": W, "height": H})
        print("wrote", path)
    with open(os.path.join(out, "manifest.json"), "w", encoding="utf-8") as f:
        json.dump({"templates": manifest}, f, ensure_ascii=False, indent=2)
    print("wrote manifest.json")


if __name__ == "__main__":
    main()
