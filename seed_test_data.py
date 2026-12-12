"""生成 300 床位养老机构测试数据（南山养老中心），导入 CRMEB 本地库。

机构画像：
- 床位 300 张：单人间 60 间、双人间 90 间（180 床）、四人间 15 间（60 床）
- 入住率约 85%：255 位在住老人 + 180 位家属会员
- 服务目录：床位/护理/餐饮/康复/文娱/健康 6 大类 18 项服务
- 订单：本月 255 笔月费订单（床位+护理+餐饮）+ 近三月 200 笔散单
- 卡券：4 类营销券并向会员发放

用法：python3 seed_test_data.py > seed.sql && mysql crmeb < seed.sql
所有测试数据以手机号段 1390000xxxx / 订单号 YL 前缀标记，可清理。
"""

import random
import time

random.seed(20261212)
NOW = int(time.time())
DAY = 86400

SURNAMES = "王李张刘陈杨黄赵吴周徐孙胡朱高林何郭马罗梁宋郑谢韩唐冯于董萧程曹袁邓许傅沈曾彭吕苏卢蒋蔡贾丁魏薛叶阎余潘杜戴夏钟汪田任姜范方石姚谭廖邹熊金陆郝孔白崔康毛邱秦江史顾侯邵孟龙万段雷钱汤尹黎易常武莫贺赖龚文"
GIVEN_M = "建国建军志强国强文斌海涛永强国栋建华明轩子豪浩然天佑文博思远"
GIVEN_F = "秀英秀兰玉兰桂英淑珍春梅秋菊冬梅雪梅玉梅凤英翠兰美玲丽华"


def name():
    if random.random() < 0.55:
        return random.choice(SURNAMES) + random.choice(
            [GIVEN_F[i:i + 2] for i in range(0, len(GIVEN_F), 2)])
    return random.choice(SURNAMES) + random.choice(
        [GIVEN_M[i:i + 2] for i in range(0, len(GIVEN_M), 2)])


def esc(s):
    return str(s).replace("'", "''")


out = []
out.append("SET SESSION sql_mode='';")
out.append("START TRANSACTION;")

# ---------- 服务分类 ----------
CATEGORIES = ["床位服务", "护理服务", "餐饮服务", "康复理疗", "文娱活动", "健康管理"]
cat_ids = {}
for i, c in enumerate(CATEGORIES):
    cid = 9001 + i
    cat_ids[c] = cid
    out.append(
        f"INSERT INTO eb_store_category (id,pid,cate_name,sort,pic,is_show,add_time,big_pic) "
        f"VALUES ({cid},0,'{c}',{100 - i},'',1,{NOW},'') "
        f"ON DUPLICATE KEY UPDATE cate_name=VALUES(cate_name);")

# ---------- 服务商品 ----------
# (名称, 分类, 价格, 原价, 单位, 简介)
PRODUCTS = [
    ("单人间床位费（月）", "床位服务", 6800, 7500, "月", "独立卫浴，朝南，含水电暖"),
    ("双人间床位费（月）", "床位服务", 4800, 5300, "月", "双人合住，独立卫浴"),
    ("四人间床位费（月）", "床位服务", 3500, 3900, "月", "经济型多人间，公共卫浴"),
    ("短期托养（天）", "床位服务", 300, 360, "天", "日托/周托，含三餐与基础护理"),
    ("一级护理（月）", "护理服务", 1800, 2000, "月", "自理老人，生活照料与巡视"),
    ("二级护理（月）", "护理服务", 2800, 3100, "月", "半自理，协助起居与用药管理"),
    ("三级护理（月）", "护理服务", 4200, 4600, "月", "失能照护，翻身拍背与康复训练"),
    ("特级护理（月）", "护理服务", 6000, 6600, "月", "失智/重度失能专区，一对一时段照护"),
    ("助浴服务（次）", "护理服务", 80, 100, "次", "专业助浴，防跌倒设施"),
    ("陪诊服务（次）", "护理服务", 200, 260, "次", "陪同就医、取药、沟通医嘱"),
    ("营养餐包（月）", "餐饮服务", 1500, 1680, "月", "三餐两点，低盐低糖可选"),
    ("糖尿病专餐（月）", "餐饮服务", 1800, 1980, "月", "营养师配餐，血糖监测配合"),
    ("康复理疗（次）", "康复理疗", 180, 220, "次", "理疗师一对一，含评估"),
    ("中医推拿（次）", "康复理疗", 120, 150, "次", "舒筋活络，缓解肩颈腰腿痛"),
    ("节日主题活动", "文娱活动", 0, 0, "次", "重阳/春节等节日庆典，家属可参加"),
    ("书画手工课程（月）", "文娱活动", 299, 399, "月", "每周两次，材料全包"),
    ("年度健康体检套餐", "健康管理", 899, 1299, "次", "含心电图、骨密度、慢病筛查"),
    ("日间照料体验券", "健康管理", 99, 299, "次", "体验一天日间照料与营养午餐"),
]
prod_ids = {}
for i, (pname, cate, price, ot, unit, intro) in enumerate(PRODUCTS):
    pid = 9101 + i
    prod_ids[pname] = (pid, price)
    out.append(
        "INSERT INTO eb_product_center (id,product_type,name,intro,keyword,image,slider_image,"
        "price,original_price,vip_price,stock,sales,virtual_sales,views,cate_id,sort_order,"
        "unit_name,spec_type,is_show,is_del,add_time,update_time) VALUES "
        f"({pid},'normal','{esc(pname)}','{esc(intro)}','养老,{esc(cate)}','','[]',"
        f"{price},{ot},{price},9999,{random.randint(20, 300)},0,{random.randint(200, 3000)},"
        f"{cat_ids[cate]},{100 - i},'{unit}',0,1,0,{NOW},{NOW}) "
        "ON DUPLICATE KEY UPDATE name=VALUES(name),price=VALUES(price);")
    out.append(
        "INSERT INTO eb_store_product_attr_value (product_id,suk,stock,sales,price,`unique`,"
        "ot_price,vip_price,type,is_show,is_default_select) VALUES "
        f"({pid},'默认',{9999},{random.randint(20, 300)},{price},'yl{pid}',{ot},{price},0,1,1) "
        "ON DUPLICATE KEY UPDATE price=VALUES(price);")

# ---------- 用户：255 位在住老人 + 180 位家属 ----------
ROOM_PLAN = [("单人间床位费（月）", 51), ("双人间床位费（月）", 153),
             ("四人间床位费（月）", 51)]  # 合计 255，入住率 85%
CARE_PLAN = [("一级护理（月）", 0.40), ("二级护理（月）", 0.35),
             ("三级护理（月）", 0.18), ("特级护理（月）", 0.07)]

residents = []  # (uid, room_product, care_product)
uid = 920001
phone_seq = 0


def next_phone():
    global phone_seq
    phone_seq += 1
    return f"1390000{phone_seq:04d}"


def pick_care():
    r = random.random()
    acc = 0
    for pname, w in CARE_PLAN:
        acc += w
        if r <= acc:
            return pname
    return CARE_PLAN[-1][0]


for room, count in ROOM_PLAN:
    for _ in range(count):
        care = pick_care()
        age = random.randint(70, 95)
        birthday = NOW - age * 365 * DAY - random.randint(0, 364) * DAY
        join = NOW - random.randint(30, 900) * DAY
        level = random.choices([1, 2, 3, 4, 5], weights=[3, 4, 2, 1, 0.3])[0]
        out.append(
            "INSERT INTO eb_user (uid,account,pwd,real_name,birthday,nickname,phone,"
            "add_time,now_money,integral,exp,status,level,user_type,pay_count,is_del) VALUES "
            f"({uid},'{next_phone()}','','{name()}',{birthday},'','{next_phone()}',"
            f"{join},{random.choice([0, 500, 1000, 2000, 5000])},"
            f"{random.randint(0, 8000)},{random.randint(0, 5000)},1,{level},0,"
            f"{random.randint(1, 24)},0) ON DUPLICATE KEY UPDATE real_name=VALUES(real_name);")
        residents.append((uid, room, care))
        uid += 1

family_uids = []
for _ in range(180):
    join = NOW - random.randint(10, 700) * DAY
    out.append(
        "INSERT INTO eb_user (uid,account,pwd,real_name,nickname,phone,add_time,"
        "now_money,integral,exp,status,level,user_type,pay_count,is_del) VALUES "
        f"({uid},'{next_phone()}','','{name()}','','{next_phone()}',{join},"
        f"{random.choice([0, 200, 1000])},{random.randint(0, 3000)},"
        f"{random.randint(0, 2000)},1,{random.randint(1, 3)},0,"
        f"{random.randint(0, 12)},0) ON DUPLICATE KEY UPDATE real_name=VALUES(real_name);")
    family_uids.append(uid)
    uid += 1

# ---------- 营销卡券 ----------
COUPONS = [
    ("新入住立减2000元", 2000, 5000, 100),
    ("日间照料体验券抵扣", 99, 99, 300),
    ("康复理疗立减50元", 50, 180, 500),
    ("家属探访餐券", 30, 60, 1000),
]
coupon_ids = []
for i, (title, price, use_min, total) in enumerate(COUPONS):
    cid = 9301 + i
    coupon_ids.append((cid, title, price, use_min))
    out.append(
        "INSERT INTO eb_store_coupon_issue (id,cid,coupon_title,start_time,end_time,"
        "total_count,remain_count,receive_limit,is_permanent,status,add_time,title,"
        "coupon_price,use_min_price,coupon_time,type,receive_type) VALUES "
        f"({cid},{cid},'{title}',{NOW - 30 * DAY},{NOW + 60 * DAY},{total},"
        f"{total - random.randint(10, 80)},1,0,1,{NOW},'{title}',{price},{use_min},30,0,0) "
        "ON DUPLICATE KEY UPDATE coupon_title=VALUES(coupon_title);")

all_uids = [r[0] for r in residents] + family_uids
for cid, title, price, use_min in coupon_ids:
    for u in random.sample(all_uids, k=min(120, len(all_uids))):
        out.append(
            "INSERT INTO eb_store_coupon_user (cid,uid,coupon_title,coupon_price,"
            "use_min_price,add_time,start_time,end_time,use_time,type,status,is_fail) VALUES "
            f"({cid},{u},'{title}',{price},{use_min},{NOW - random.randint(0, 20) * DAY},"
            f"{NOW - 20 * DAY},{NOW + 40 * DAY},0,0,0,0);")

# ---------- 订单：本月月费 + 近三月散单 ----------
order_seq = 0


def order(u, title, total, add_time, paid=True):
    global order_seq
    order_seq += 1
    ono = f"YL{add_time}{order_seq:05d}"
    pay_time = add_time + random.randint(600, 86400) if paid else 0
    status = 2 if paid else 0
    out.append(
        "INSERT INTO eb_order_center (order_no,source_type,source_id,uid,status_code,pay_status,total_price,"
        "pay_price,pay_type,total_num,title,add_time,pay_time,is_del) VALUES "
        f"('{ono}',9,{order_seq},{u},{status},{1 if paid else 0},{total},{total if paid else 0},"
        f"'weixin',1,'{esc(title)}',{add_time},{pay_time},0);")


month_start = NOW - 10 * DAY
for u, room, care in residents:
    total = prod_ids[room][1] + prod_ids[care][1] + prod_ids["营养餐包（月）"][1]
    order(u, f"月费：{room}+{care}+营养餐包", total,
          month_start + random.randint(0, 5) * DAY,
          paid=random.random() < 0.92)

SCATTER = ["康复理疗（次）", "中医推拿（次）", "助浴服务（次）", "陪诊服务（次）",
           "年度健康体检套餐", "日间照料体验券", "书画手工课程（月）", "短期托养（天）"]
for _ in range(200):
    pname = random.choice(SCATTER)
    order(random.choice(all_uids), pname, prod_ids[pname][1],
          NOW - random.randint(1, 90) * DAY, paid=random.random() < 0.97)

out.append("COMMIT;")
print("\n".join(out))
print(f"-- residents={len(residents)} family={len(family_uids)} orders={order_seq}",
      file=__import__("sys").stderr)
