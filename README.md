# 养老营销通用智能体

养老领域营销通用智能体：基于 LangGraph 二次开发，功能点设计为原子应用
（可靠最小化功能），既可被智能体编排，也可通过 API/MCP 与其它系统对接。

实施底座：CRMEB（营销底座）+ OpenSCRM（企微私域）+ vue-fabric-editor（海报编辑器），
均为 Apache-2.0 / MIT 开源项目二次开发。

## 阶段 1（已落地验证，2026-12-12）

- `atoms.py`：原子应用注册表，统一契约（输入/输出 schema + 风险等级 L0–L3
  + 幂等 + 结构化错误），已实现 14 个：
  经营汇总、未缴查询、服务目录、催缴话术、一周内容包、
  活动创建/报名/名单、卡券发放/统计、线索创建/查询/跟进话术/阶段推进
- `agent_demo.py`：LangGraph 编排演示（月费催缴、一周营销内容包），
  L3 动作人工确认中断，checkpoint 跨进程续跑
- `demo_campaign.py`：开放日营销闭环演示（活动→报名→发券→线索漏斗→跟进）
- `seed_test_data.py`：300 床位养老机构测试数据生成（导入 CRMEB）
- `customize_h5.py`：H5 养老场景定制（服务配图、首页 DIY、隐藏默认分类）
- `poster-templates/`：养老海报模板（vue-fabric-editor / fabric.js JSON）
- `stage0_prototype.py`：阶段 0 技术验证原型（状态图+确认+续跑）

运行：
本地运行前先把 `.env.example` 复制为 `.env` 并填入本地 CRMEB MySQL 口令（`.env` 不入仓）；代码不硬编码口令。
```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python agent_demo.py start fee_reminder   # 运行到 L3 确认点暂停
.venv/bin/python agent_demo.py approve              # 新进程恢复并批准
.venv/bin/python agent_demo.py start weekly_package
.venv/bin/python demo_campaign.py
```

## 下一步（阶段 2）
接大模型生成、原子应用暴露 REST/MCP、RAGFlow 知识库、企微真实对接。
待决策：试点机构、南山云对接深度、大模型选型。
