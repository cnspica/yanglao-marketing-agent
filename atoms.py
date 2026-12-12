"""原子应用层：可靠的最小化功能，统一契约，可独立对接其他系统。

契约：每个原子应用 = 单一职责 + 输入/输出 schema + 风险等级（L0-L3）
+ 幂等（只读或纯生成）+ 结构化错误。注册表 REGISTRY 供智能体编排发现，
后续可一键暴露为 REST API / MCP 工具。

数据源：本地 CRMEB MySQL（只读查询）。生产环境改为 CRMEB OpenAPI。
内容生成：当前为模板+真实数据插值；接入大模型后替换 generate 内部实现，
契约不变。
"""

import os
import time
from dataclasses import dataclass, field
from typing import Callable

import pymysql

def _db_password():
    """本地口令只从环境变量或同目录 .env 读取，不写进代码仓库。"""
    if os.environ.get("CRMEB_DB_PASSWORD"):
        return os.environ["CRMEB_DB_PASSWORD"]
    env_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(env_file):
        for line in open(env_file, encoding="utf-8"):
            if line.startswith("CRMEB_DB_PASSWORD="):
                return line.split("=", 1)[1].strip()
    raise RuntimeError("缺少 CRMEB_DB_PASSWORD：请设置环境变量或在项目根目录 .env 中填写（见 .env.example）")

DB = dict(host=os.environ.get("CRMEB_DB_HOST", "127.0.0.1"),
          user=os.environ.get("CRMEB_DB_USER", "crmeb"), password=_db_password(),
          database="crmeb", charset="utf8mb4",
          cursorclass=pymysql.cursors.DictCursor)

INSTITUTION = {"name": "南山养老中心", "beds": 300, "phone": "400-000-0000"}


@dataclass
class Atom:
    name: str
    description: str
    risk_level: str  # L0 只读 / L1 生成 / L2 草稿待发 / L3 需人工确认执行
    input_schema: dict
    output_schema: dict
    fn: Callable = field(repr=False)

    def run(self, **kwargs):
        start = time.time()
        try:
            result = self.fn(**kwargs)
            return {"ok": True, "atom": self.name, "risk_level": self.risk_level,
                    "data": result, "elapsed_ms": int((time.time() - start) * 1000)}
        except Exception as e:
            return {"ok": False, "atom": self.name, "risk_level": self.risk_level,
                    "error": {"code": "ATOM_FAILED", "message": str(e)},
                    "elapsed_ms": int((time.time() - start) * 1000)}


def _query(sql, args=()):
    conn = pymysql.connect(**DB)
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args)
            return cur.fetchall()
    finally:
        conn.close()


def _dashboard_summary():
    occ = _query(
        "SELECT COUNT(DISTINCT uid) c FROM eb_order_center "
        "WHERE order_no LIKE 'YL%%' AND title LIKE '月费%%'")[0]["c"]
    paid = _query(
        "SELECT ROUND(SUM(pay_price)) s, COUNT(*) c FROM eb_order_center "
        "WHERE order_no LIKE 'YL%%' AND title LIKE '月费%%' AND pay_status=1")[0]
    unpaid = _query(
        "SELECT COUNT(*) c, ROUND(SUM(total_price)) s FROM eb_order_center "
        "WHERE order_no LIKE 'YL%%' AND title LIKE '月费%%' AND pay_status=0")[0]
    users = _query("SELECT COUNT(*) c FROM eb_user WHERE uid>=920001")[0]["c"]
    return {"institution": INSTITUTION["name"], "beds": INSTITUTION["beds"],
            "residents": occ,
            "occupancy_rate": round(occ / INSTITUTION["beds"], 3),
            "members": users,
            "monthly_fee_paid": float(paid["s"] or 0),
            "monthly_fee_paid_count": paid["c"],
            "monthly_fee_unpaid": float(unpaid["s"] or 0),
            "monthly_fee_unpaid_count": unpaid["c"]}


def _unpaid_fees(limit=50):
    rows = _query(
        "SELECT o.order_no, o.uid, u.real_name, u.phone, o.title, "
        "o.total_price, o.add_time FROM eb_order_center o "
        "JOIN eb_user u ON u.uid=o.uid "
        "WHERE o.order_no LIKE 'YL%%' AND o.title LIKE '月费%%' AND o.pay_status=0 "
        "ORDER BY o.total_price DESC LIMIT %s", (limit,))
    for r in rows:
        r["total_price"] = float(r["total_price"])
        r["days_overdue"] = max(0, int((time.time() - r["add_time"]) // 86400))
    return {"count": len(rows),
            "total_amount": sum(r["total_price"] for r in rows),
            "items": rows}


def _service_catalog():
    rows = _query(
        "SELECT p.id, p.name, p.intro, p.price, p.unit_name, c.cate_name "
        "FROM eb_product_center p LEFT JOIN eb_store_category c ON c.id=p.cate_id "
        "WHERE p.id>=9101 AND p.is_show=1 ORDER BY p.sort_order DESC")
    for r in rows:
        r["price"] = float(r["price"])
    return {"count": len(rows), "items": rows}


def _fee_reminder_messages(unpaid_items):
    msgs = []
    for it in unpaid_items:
        msgs.append({
            "uid": it["uid"], "name": it["real_name"], "phone": it["phone"],
            "amount": it["total_price"],
            "channel_suggestion": "企微私聊家属，逾期7天以上电话跟进",
            "message": (
                f"您好，我是{INSTITUTION['name']}的客服。{it['real_name']}老人本月费用"
                f"共¥{it['total_price']:.0f}（{it['title'].replace('月费：', '')}），"
                f"已逾期{it['days_overdue']}天。您可以通过公众号/小程序在线缴纳，"
                f"也可以到院前台办理。如已缴纳请忽略，有疑问请拨打{INSTITUTION['phone']}，"
                f"感谢您的配合。"),
        })
    return {"count": len(msgs), "items": msgs,
            "note": "L2 草稿：发送前需运营确认（L3）"}


def _weekly_content_package(theme="机构开放日"):
    catalog = _service_catalog()["items"]
    featured = [c for c in catalog if c["name"] in
                ("日间照料体验券", "年度健康体检套餐", "短期托养（天）")]
    articles = [
        {"title": f"走进{INSTITUTION['name']}：{INSTITUTION['beds']}张床位背后的医养日常",
         "outline": ["机构环境与床位结构", "护理等级如何划分", "营养餐实拍", "家属探访制度"],
         "cta": "预约开放日参观"},
        {"title": "父母入住养老院前，家属最该问的5个问题",
         "outline": ["护理配比", "医疗保障", "费用构成", "退住政策", "情感陪伴"],
         "cta": "领取入住评估表"},
    ]
    posters = [
        {"template": "yanglao-open-day", "headline": theme,
         "sub": "每周六上午10点 · 参观样板间 · 试吃营养餐"},
        {"template": "yanglao-health-talk", "headline": "秋冬防跌倒专家讲座",
         "sub": "免费参加，家属可陪同"},
        {"template": "yanglao-chongyang", "headline": "敬老月活动",
         "sub": "文艺演出 · 健康义诊 · 免费理发"},
    ]
    scripts = [
        {"title": "开放日探访vlog脚本", "duration_s": 45,
         "shots": ["大门全景", "样板间", "餐厅试吃", "老人活动", "家属采访", "预约二维码"]},
        {"title": "护理员一天脚本", "duration_s": 60,
         "shots": ["晨间交班", "晨护", "康复训练", "午餐协助", "晚间巡视"]},
    ]
    copies = [
        f"【{theme}】本周六开放参观，样板间、营养餐、护理咨询一次看清，预约电话{INSTITUTION['phone']}",
        "短期托养¥300/天起，子女出差、老人术后恢复都适合，含三餐与基础护理",
        "日间照料体验券¥99，体验一天再决定，含营养午餐",
        "年度健康体检套餐¥899，含骨密度与慢病筛查，家属可陪同",
        f"{INSTITUTION['name']}现有少量双人间床位，入住立减2000元，咨询{INSTITUTION['phone']}",
    ]
    return {"theme": theme, "articles": articles, "posters": posters,
            "scripts": scripts, "copies": copies,
            "featured_services": featured,
            "note": "模板+真实服务数据生成；接大模型后升级为AI撰写，契约不变"}


REGISTRY = {a.name: a for a in [
    Atom("data.dashboard.summary", "机构经营数据汇总（入住率/月费收缴/会员数）", "L0",
         {}, {"residents": "int", "occupancy_rate": "float",
              "monthly_fee_paid": "float", "monthly_fee_unpaid_count": "int"},
         _dashboard_summary),
    Atom("data.unpaid_fees.query", "查询未缴月费名单（老人/金额/逾期天数）", "L0",
         {"limit": "int=50"}, {"count": "int", "total_amount": "float", "items": "list"},
         _unpaid_fees),
    Atom("data.service_catalog.query", "查询在售养老服务目录", "L0",
         {}, {"count": "int", "items": "list"}, _service_catalog),
    Atom("content.fee_reminder.generate", "为未缴名单生成家属催缴话术草稿", "L1",
         {"unpaid_items": "list"}, {"count": "int", "items": "list"},
         _fee_reminder_messages),
    Atom("content.weekly_package.generate", "生成一周营销内容包（热文/海报/脚本/文案）", "L1",
         {"theme": "str=机构开放日"},
         {"articles": "list", "posters": "list", "scripts": "list", "copies": "list"},
         _weekly_content_package),
]}


def list_atoms():
    return [{"name": a.name, "description": a.description,
             "risk_level": a.risk_level, "input": a.input_schema,
             "output": a.output_schema} for a in REGISTRY.values()]


def run_atom(atom_name, **kwargs):
    atom = REGISTRY.get(atom_name)
    if not atom:
        return {"ok": False, "atom": atom_name,
                "error": {"code": "ATOM_NOT_FOUND", "message": f"未知原子应用 {atom_name}"}}
    return atom.run(**kwargs)


# ---------------- 活动 / 卡券 / 线索原子应用 ----------------

def _write(sql, args=()):
    conn = pymysql.connect(**DB)
    try:
        with conn.cursor() as cur:
            cur.execute(sql, args)
            conn.commit()
            return cur.lastrowid, cur.rowcount
    finally:
        conn.close()


def _activity_create(title, theme="", start_in_days=7, capacity=50, location=""):
    start = int(time.time()) + start_in_days * 86400
    aid, _ = _write(
        "INSERT INTO eb_agent_activity (title,theme,start_time,capacity,location,add_time) "
        "VALUES (%s,%s,%s,%s,%s,%s)",
        (title, theme, start, capacity, location or INSTITUTION["name"], int(time.time())))
    return {"activity_id": aid, "title": title, "start_time": start, "capacity": capacity}


def _activity_signup(activity_id, name, phone, party_size=1, uid=0):
    act = _query("SELECT * FROM eb_agent_activity WHERE id=%s AND status=1", (activity_id,))
    if not act:
        raise ValueError(f"活动 {activity_id} 不存在或已关闭")
    signed = _query(
        "SELECT COALESCE(SUM(party_size),0) s FROM eb_agent_signup "
        "WHERE activity_id=%s AND status=1", (activity_id,))[0]["s"]
    if signed + party_size > act[0]["capacity"]:
        raise ValueError(f"名额不足：已报 {signed}/{act[0]['capacity']}")
    try:
        sid, _ = _write(
            "INSERT INTO eb_agent_signup (activity_id,uid,name,phone,party_size,add_time) "
            "VALUES (%s,%s,%s,%s,%s,%s)",
            (activity_id, uid, name, phone, party_size, int(time.time())))
    except pymysql.IntegrityError:
        return {"activity_id": activity_id, "phone": phone, "duplicated": True,
                "message": "该手机号已报名，幂等返回"}
    return {"signup_id": sid, "activity_id": activity_id, "name": name,
            "party_size": party_size, "signed_total": int(signed) + party_size,
            "capacity": act[0]["capacity"]}


def _activity_signups_query(activity_id):
    rows = _query(
        "SELECT name,phone,party_size,add_time FROM eb_agent_signup "
        "WHERE activity_id=%s AND status=1 ORDER BY add_time", (activity_id,))
    return {"activity_id": activity_id, "count": len(rows),
            "party_total": sum(r["party_size"] for r in rows), "items": rows}


def _coupon_issue(coupon_id, segment="family", limit=200):
    """向人群段发券。segment: family 家属 / residents 在住老人 / unpaid 未缴 / all 全部会员"""
    coupon = _query("SELECT * FROM eb_store_coupon_issue WHERE id=%s AND status=1",
                    (coupon_id,))
    if not coupon:
        raise ValueError(f"卡券 {coupon_id} 不存在或已停用")
    c = coupon[0]
    if segment == "family":
        uids = [r["uid"] for r in _query(
            "SELECT uid FROM eb_user WHERE uid>=920256 ORDER BY uid LIMIT %s", (limit,))]
    elif segment == "residents":
        uids = [r["uid"] for r in _query(
            "SELECT uid FROM eb_user WHERE uid>=920001 AND uid<920256 ORDER BY uid LIMIT %s",
            (limit,))]
    elif segment == "unpaid":
        uids = [r["uid"] for r in _query(
            "SELECT DISTINCT uid FROM eb_order_center WHERE order_no LIKE 'YL%%' "
            "AND title LIKE '月费%%' AND pay_status=0 LIMIT %s", (limit,))]
    else:
        uids = [r["uid"] for r in _query(
            "SELECT uid FROM eb_user WHERE uid>=920001 ORDER BY uid LIMIT %s", (limit,))]
    now = int(time.time())
    issued = 0
    for uid in uids:
        exists = _query(
            "SELECT id FROM eb_store_coupon_user WHERE cid=%s AND uid=%s AND status=0",
            (coupon_id, uid))
        if exists:
            continue
        _write(
            "INSERT INTO eb_store_coupon_user (cid,uid,coupon_title,coupon_price,"
            "use_min_price,add_time,start_time,end_time,use_time,type,status,is_fail) "
            "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,0,0,0,0)",
            (coupon_id, uid, c["coupon_title"], c["coupon_price"], c["use_min_price"],
             now, now, now + 30 * 86400))
        issued += 1
    _write("UPDATE eb_store_coupon_issue SET remain_count=GREATEST(remain_count-%s,0) "
           "WHERE id=%s", (issued, coupon_id))
    return {"coupon_id": coupon_id, "coupon_title": c["coupon_title"],
            "segment": segment, "target_users": len(uids), "issued": issued,
            "skipped_existing": len(uids) - issued}


def _coupon_stats():
    rows = _query(
        "SELECT cid, coupon_title, COUNT(*) issued, "
        "SUM(CASE WHEN status=1 THEN 1 ELSE 0 END) used "
        "FROM eb_store_coupon_user GROUP BY cid, coupon_title")
    for r in rows:
        r["used"] = int(r["used"] or 0)
    return {"items": rows}


def _lead_create(name, phone, source="开放日", intent=""):
    now = int(time.time())
    try:
        lid, _ = _write(
            "INSERT INTO eb_agent_lead (name,phone,source,intent,add_time,update_time) "
            "VALUES (%s,%s,%s,%s,%s,%s)", (name, phone, source, intent, now, now))
    except pymysql.IntegrityError:
        return {"phone": phone, "duplicated": True, "message": "线索已存在，幂等返回"}
    return {"lead_id": lid, "name": name, "source": source, "stage": "new"}


def _lead_query(stage=None, limit=50):
    if stage:
        rows = _query("SELECT * FROM eb_agent_lead WHERE stage=%s ORDER BY add_time DESC "
                      "LIMIT %s", (stage, limit))
    else:
        rows = _query("SELECT * FROM eb_agent_lead ORDER BY add_time DESC LIMIT %s",
                      (limit,))
    funnel = _query("SELECT stage, COUNT(*) c FROM eb_agent_lead GROUP BY stage")
    return {"count": len(rows), "funnel": {r["stage"]: r["c"] for r in funnel},
            "items": rows}


def _lead_followup_generate(leads):
    scripts = {
        "new": "您好，我是{inst}的客服，您之前咨询过{intent}。这周六我们有开放日，可以参观样板间、试吃营养餐，您方便带老人一起来看看吗？",
        "contacted": "您好，上次聊到{intent}，我帮您确认了：目前还有少量床位，入住立减2000元。您看这周哪天方便来院里详细了解？",
        "visited": "您好，感谢您上次来院参观。针对{intent}，我们准备了入住评估和费用测算，您方便时我发给您参考。",
        "evaluating": "您好，关于{intent}的评估结果出来了，护理等级和月费明细我整理好了。您看是电话沟通还是来院面谈？",
    }
    out = []
    for lead in leads:
        tpl = scripts.get(lead["stage"], scripts["new"])
        out.append({"lead_id": lead["id"], "name": lead["name"], "phone": lead["phone"],
                    "stage": lead["stage"],
                    "script": tpl.format(inst=INSTITUTION["name"],
                                         intent=lead["intent"] or "入住养老")})
    return {"count": len(out), "items": out, "note": "L2 草稿：外呼/发送前需确认（L3）"}


def _lead_update_stage(lead_id, stage):
    valid = ("new", "contacted", "visited", "evaluating", "signed", "lost")
    if stage not in valid:
        raise ValueError(f"stage 必须是 {valid} 之一")
    _, n = _write("UPDATE eb_agent_lead SET stage=%s, update_time=%s WHERE id=%s",
                  (stage, int(time.time()), lead_id))
    if n == 0:
        raise ValueError(f"线索 {lead_id} 不存在")
    return {"lead_id": lead_id, "stage": stage}


for _atom in [
    Atom("activity.create", "创建营销活动（开放日/讲座/节日活动）", "L2",
         {"title": "str", "theme": "str", "start_in_days": "int=7", "capacity": "int=50"},
         {"activity_id": "int"}, _activity_create),
    Atom("activity.signup", "活动报名（名额校验+手机号幂等）", "L2",
         {"activity_id": "int", "name": "str", "phone": "str", "party_size": "int=1"},
         {"signup_id": "int", "signed_total": "int"}, _activity_signup),
    Atom("activity.signups.query", "查询活动报名名单", "L0",
         {"activity_id": "int"}, {"count": "int", "party_total": "int", "items": "list"},
         _activity_signups_query),
    Atom("coupon.issue", "向人群段发放卡券（家属/在住/未缴/全部）", "L3",
         {"coupon_id": "int", "segment": "str=family", "limit": "int=200"},
         {"issued": "int", "skipped_existing": "int"}, _coupon_issue),
    Atom("coupon.stats.query", "卡券发放/核销统计", "L0",
         {}, {"items": "list"}, _coupon_stats),
    Atom("lead.create", "创建营销线索（手机号幂等）", "L2",
         {"name": "str", "phone": "str", "source": "str", "intent": "str"},
         {"lead_id": "int", "stage": "str"}, _lead_create),
    Atom("lead.query", "查询线索与漏斗分布", "L0",
         {"stage": "str?", "limit": "int=50"},
         {"count": "int", "funnel": "dict", "items": "list"}, _lead_query),
    Atom("lead.followup.generate", "按线索阶段生成跟进话术草稿", "L1",
         {"leads": "list"}, {"count": "int", "items": "list"}, _lead_followup_generate),
    Atom("lead.update_stage", "推进线索阶段", "L2",
         {"lead_id": "int", "stage": "new|contacted|visited|evaluating|signed|lost"},
         {"lead_id": "int", "stage": "str"}, _lead_update_stage),
]:
    REGISTRY[_atom.name] = _atom
