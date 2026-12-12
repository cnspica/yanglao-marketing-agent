# 养老营销通用智能体

养老领域营销通用智能体：基于 LangGraph 二次开发，功能点设计为原子应用
（可靠最小化功能），既可被智能体编排，也可通过 API/MCP 与其它系统对接。

## 文档
- 方案：养老营销通用智能体方案 v0.2（LangGraph 二开版）
- 选型：养老营销开源系统功能对照表

## 阶段 0 技术验证原型（已通过，2026-12-12）
`stage0_prototype.py`：LangGraph 1.3.3 状态图
规划 → 原子应用生成内容包草稿 → 人工确认中断（L3）→ 原子应用发布。

验证结果：
- 人工确认：发布前图暂停（interrupt），批准后继续、驳回后终止，两条路径均通过
- 检查点续跑：状态写入 SQLite 检查点，进程退出后新进程恢复续跑（重启可恢复）
- 原子应用契约：标识/版本/风险等级/幂等键，mock 实现，后续替换为 MCP 工具

运行：
```
.venv/bin/python stage0_prototype.py start    # 运行到确认点暂停
.venv/bin/python stage0_prototype.py approve  # 新进程恢复并批准
.venv/bin/python stage0_prototype.py reject   # 新进程恢复并驳回
```
注：原型检查点用 SQLite，生产按方案换 Postgres。

## 下一步（阶段 1）
内容组 6 个 P0 原子应用接真实生成能力，跑通「一周营销内容包」闭环。
待决策：试点站点、南山云对接深度。
