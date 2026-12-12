"""养老场景 H5 定制：服务配图 + 首页 DIY（轮播/导航/搜索词）+ 分类图标。

生成图片写入 CRMEB backend/public/uploads/yanglao/，
更新 eb_product_center / eb_store_category / eb_theme.home_data。
本地联调图片域名为 http://localhost:8321，生产部署时批量替换域名即可。
"""

import json
import os
import subprocess

from PIL import Image, ImageDraw, ImageFont

BASE = os.path.expanduser(
    "~/workspace/yanglao-marketing-agent/vendor/crmeb/backend/public/uploads/yanglao")
HOST = "http://localhost:8321"
FONT = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"
if not os.path.exists(FONT):
    FONT = "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc"

CATE_COLORS = {
    "床位服务": (46, 125, 82), "护理服务": (44, 95, 138),
    "餐饮服务": (192, 110, 40), "康复理疗": (120, 80, 160),
    "文娱活动": (192, 57, 43), "健康管理": (30, 140, 140),
}

PRODUCTS = [
    (9101, "单人间床位费", "床位服务", "¥6800/月"), (9102, "双人间床位费", "床位服务", "¥4800/月"),
    (9103, "四人间床位费", "床位服务", "¥3500/月"), (9104, "短期托养", "床位服务", "¥300/天"),
    (9105, "一级护理", "护理服务", "¥1800/月"), (9106, "二级护理", "护理服务", "¥2800/月"),
    (9107, "三级护理", "护理服务", "¥4200/月"), (9108, "特级护理", "护理服务", "¥6000/月"),
    (9109, "助浴服务", "护理服务", "¥80/次"), (9110, "陪诊服务", "护理服务", "¥200/次"),
    (9111, "营养餐包", "餐饮服务", "¥1500/月"), (9112, "糖尿病专餐", "餐饮服务", "¥1800/月"),
    (9113, "康复理疗", "康复理疗", "¥180/次"), (9114, "中医推拿", "康复理疗", "¥120/次"),
    (9115, "节日主题活动", "文娱活动", "免费参加"), (9116, "书画手工课程", "文娱活动", "¥299/月"),
    (9117, "健康体检套餐", "健康管理", "¥899/次"), (9118, "日间照料体验", "健康管理", "¥99/次"),
]

MENUS = ["床位服务", "护理服务", "餐饮服务", "康复理疗",
         "文娱活动", "健康管理", "开放日", "联系我们"]

BANNERS = [
    ("南山养老中心", "300张床位 · 医养结合 · 家属放心", (46, 125, 82)),
    ("机构开放日", "每周六上午10点 · 参观样板间试吃营养餐", (44, 95, 138)),
    ("重阳敬老活动", "文艺演出 · 健康义诊 · 免费理发", (192, 57, 43)),
]


def font(size):
    return ImageFont.truetype(FONT, size)


def gradient(w, h, color):
    img = Image.new("RGB", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        f = y / h
        d.line([(0, y), (w, y)], fill=tuple(
            int(c + (255 - c) * 0.35 * f) for c in color))
    return img


def center_text(d, w, y, text, fnt, fill=(255, 255, 255)):
    box = d.textbbox((0, 0), text, font=fnt)
    d.text(((w - (box[2] - box[0])) / 2, y), text, font=fnt, fill=fill)


def make_images():
    os.makedirs(BASE, exist_ok=True)
    for pid, name, cate, price in PRODUCTS:
        img = gradient(750, 750, CATE_COLORS[cate])
        d = ImageDraw.Draw(img)
        center_text(d, 750, 250, cate, font(44), (255, 255, 255))
        center_text(d, 750, 340, name, font(76))
        center_text(d, 750, 480, price, font(52), (255, 240, 200))
        img.save(f"{BASE}/product_{pid}.png")
    for i, name in enumerate(MENUS):
        color = CATE_COLORS.get(name, (90, 90, 90))
        img = Image.new("RGBA", (180, 180), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse([10, 10, 170, 170], fill=color + (255,))
        center_text(d, 180, 62, name[:2], font(52))
        img.save(f"{BASE}/menu_{i}.png")
    for i, (title, sub, color) in enumerate(BANNERS):
        img = gradient(750, 360, color)
        d = ImageDraw.Draw(img)
        center_text(d, 750, 110, title, font(72))
        center_text(d, 750, 220, sub, font(36), (255, 240, 200))
        img.save(f"{BASE}/banner_{i}.png")
    print("images done")


def _mysql_env():
    """口令走 MYSQL_PWD 环境变量，不出现在命令行参数和代码里。"""
    env = dict(os.environ)
    if not env.get("CRMEB_DB_PASSWORD"):
        env_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
        if os.path.exists(env_file):
            for line in open(env_file, encoding="utf-8"):
                if line.startswith("CRMEB_DB_PASSWORD="):
                    env["CRMEB_DB_PASSWORD"] = line.split("=", 1)[1].strip()
    if not env.get("CRMEB_DB_PASSWORD"):
        raise RuntimeError("缺少 CRMEB_DB_PASSWORD：请设置环境变量或在项目根目录 .env 中填写（见 .env.example）")
    env["MYSQL_PWD"] = env["CRMEB_DB_PASSWORD"]
    return env


def sql(stmt):
    subprocess.run(
        ["mysql", "-ucrmeb", "--default-character-set=utf8mb4",
         "crmeb", "-e", stmt], check=True, capture_output=True, env=_mysql_env())


def update_db():
    for pid, *_ in PRODUCTS:
        url = f"{HOST}/uploads/yanglao/product_{pid}.png"
        sql(f"UPDATE eb_product_center SET image='{url}',"
            f"slider_image='[\"{url}\"]' WHERE id={pid};")
    for i, cate in enumerate(CATE_COLORS):
        sql(f"UPDATE eb_store_category SET pic='{HOST}/uploads/yanglao/menu_{i}.png' "
            f"WHERE cate_name='{cate}';")
    print("product/category images updated")


def update_home_diy():
    out = subprocess.run(
        ["mysql", "-ucrmeb", "--default-character-set=utf8mb4",
         "-N", "-B", "crmeb", "-e", "SELECT home_data FROM eb_theme WHERE is_use=1 LIMIT 1;"],
        check=True, capture_output=True, text=True, env=_mysql_env())
    data = json.loads(out.stdout.strip())
    for comp in data['value'].values():
        name = comp.get("name")
        if name == "menus":
            comp["menuConfig"]["list"] = [
                {"img": f"{HOST}/uploads/yanglao/menu_{i}.png", "type": 0,
                 "show": True, "icon": "",
                 "info": [{"title": "标题", "value": m, "tips": "选填，不超过4个字", "max": 4},
                          {"title": "链接", "value": "/pages/goods_cate/goods_cate",
                           "tips": "请输入链接", "max": 100}]}
                for i, m in enumerate(MENUS)]
            comp["rowsNum"]["tabVal"] = 1  # 2行
        elif name == "swiperBg":
            comp["swiperConfig"]["list"] = [
                {"img": f"{HOST}/uploads/yanglao/banner_{i}.png", "imgTitle": t,
                 "info": [{"title": "链接", "value": "", "tips": "请输入链接", "max": 100}]}
                for i, (t, _, _) in enumerate(BANNERS)]
        elif name == "headerSerch":
            comp["tipConfig"]["value"] = "搜索服务：床位/护理/体检"
            comp["hotWords"]["list"] = [{"val": w} for w in
                                        ("床位费", "护理", "体检", "体验券")]
    payload = json.dumps(data, ensure_ascii=False).replace("'", "''")
    sql(f"UPDATE eb_theme SET home_data='{payload}' WHERE is_use=1;")
    print("home diy updated")


if __name__ == "__main__":
    make_images()
    update_db()
    update_home_diy()
