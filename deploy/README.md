# 测试版部署包

养老营销通用智能体测试版：CRMEB 营销底座 + OpenSCRM 企微私域 +
vue-fabric-editor 海报编辑器 + LangGraph 智能体（14 个原子应用）。

## 包内容

| 路径 | 内容 |
|---|---|
| `atoms.py` / `agent_demo.py` / `demo_campaign.py` | 智能体与原子应用 |
| `seed_test_data.py` / `customize_h5.py` | 300 床位测试数据 / H5 养老定制 |
| `poster-templates/` | 养老海报模板 |
| `deploy/versions.lock` | 上游底座锁定版本 |
| `deploy/.env.example` | 全部环境变量模板 |
| `deploy/init.sh` | 一键初始化脚本 |

上游底座不在包内，init.sh 按锁定版本拉取：
CRMEB `2cc408c`、OpenSCRM `49cd82d`、vue-fabric-editor `b9ab0d2`。

## 部署步骤

前置：git、docker + docker compose、Node 20+、pnpm 8、Go 1.22、Python 3.12。
服务器建议 4 核 8GB 起。

```bash
tar xzf yanglao-marketing-agent-deploy.tar.gz
cd yanglao-marketing-agent
cp deploy/.env.example .env   # 修改所有口令
bash deploy/init.sh
```

init.sh 依次：拉底座 → 打养老补丁 → CRMEB 官方 Docker 安装 →
构建后台/H5/海报前端 → 编译 OpenSCRM → 建智能体 venv →
提示数据初始化命令（装插件模块、灌测试数据、养老定制）。

## 端口

| 服务 | 默认端口 |
|---|---|
| CRMEB 后端 API | 8321 |
| 后台前端 | 5174 |
| H5 家属端 | 5175 |
| OpenSCRM API | 9001 |
| 海报编辑器 | 5173 |

生产/对外测试请用 Nginx 反代 + HTTPS，静态前端托管构建产物，
图片域名在 `customize_h5.py` 的 HOST 常量批量替换。

## 必改项（上线前检查单）

- [ ] `.env` 全部口令改为强口令，CRMEB compose 与 backend/.env 同步
- [ ] CRMEB 后台默认账号 admin/crmeb.com 改密
- [ ] OpenSCRM config.yaml：数据库/Redis 口令、企微凭据、
      CallbackAesKey 为 43 位 base64（否则启动 panic）
- [ ] MySQL 全链路 utf8mb4、sql_mode 去掉 ONLY_FULL_GROUP_BY
      （Docker 官方镜像已处理；裸装见本地部署文档）
- [ ] 插件模块已装：product_normal / product_virtual / user_signin / channel/h5
- [ ] 数据库与 uploads 每日备份

## 已知限制

- 内容生成为模板+真实数据插值，大模型接入在阶段 2（.env 已预留 LLM_*）
- OpenSCRM 上游维护停滞，企微功能需真实凭据验证
- 催缴/跟进消息真实发送待企微或短信通道，当前为队列文件
