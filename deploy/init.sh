#!/usr/bin/env bash
# 养老营销通用智能体 · 测试版一键初始化
# 用法：cp deploy/.env.example .env && 修改口令 && bash deploy/init.sh
# 前置：git / docker + docker compose / node 20+ / pnpm 8 / go 1.22 / python 3.12
set -euo pipefail
cd "$(dirname "$0")/.."
ROOT="$(pwd)"
source deploy/versions.lock
[ -f .env ] || { echo "缺少 .env，请先 cp deploy/.env.example .env 并修改口令"; exit 1; }
set -a; source .env; set +a

echo "== 1/7 拉取上游底座（锁定版本）=="
clone_pin() { # repo commit dir
  if [ ! -d "$3/.git" ]; then git clone "$1" "$3"; fi
  git -C "$3" fetch --depth 1 origin "$2" && git -C "$3" checkout -q "$2"
}
mkdir -p vendor
clone_pin "$CRMEB_REPO"    "$CRMEB_COMMIT"    vendor/crmeb
clone_pin "$OPENSCRM_REPO" "$OPENSCRM_COMMIT" vendor/openscrm-api-server
clone_pin "$POSTER_REPO"   "$POSTER_COMMIT"   vendor/vue-fabric-editor

echo "== 2/7 应用养老定制补丁 =="
# 后台/H5 接口地址指向本地后端
sed -i "s/localhost:8011/localhost:${CRMEB_PORT}/g" \
  vendor/crmeb/frontend/admin/vite.config.* 2>/dev/null || true
sed -i "s|UNI_APP_API_URL = .*|UNI_APP_API_URL = http://localhost:${CRMEB_PORT}|" \
  vendor/crmeb/frontend/uni-app/.env.development
# 海报模板进编辑器
mkdir -p vendor/vue-fabric-editor/public/templates/yanglao
cp poster-templates/*.json vendor/vue-fabric-editor/public/templates/yanglao/

echo "== 3/7 CRMEB 底座（官方 Docker）=="
# 官方 compose 默认口令须与 .env 对齐；生产请改 vendor/crmeb/docker-compose.yml
# 及 backend/.env 中的数据库/Redis 口令与 APP_KEY
(cd vendor/crmeb && ./run.sh install)

echo "== 4/7 构建前端（后台 / H5 / 海报编辑器）=="
(cd vendor/crmeb/frontend/admin && npm install --no-audit --no-fund && npm run build)
(cd vendor/crmeb/frontend/uni-app && npm install --no-audit --no-fund && npm run build:h5)
(cd vendor/vue-fabric-editor && pnpm install && pnpm build)

echo "== 5/7 OpenSCRM 编译与配置 =="
(cd vendor/openscrm-api-server && GOPROXY=https://goproxy.cn,direct go build -o openscrm-server .)
echo "请按 deploy/README.md 填写 vendor/openscrm-api-server/conf/config.yaml"
echo "（数据库/Redis 口令、企微凭据、CallbackAesKey 43位base64），再启动 ./openscrm-server"

echo "== 6/7 智能体环境 =="
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

echo "== 7/7 初始化数据（模块安装 + 测试数据 + 养老定制）=="
echo "后端起来后执行："
echo "  1) 登录后台改默认口令 admin/crmeb.com -> \$CRMEB_ADMIN_PASSWORD"
echo "  2) POST /adminapi/module/install 依次装 product_normal product_virtual user_signin channel/h5"
echo "  3) python3 seed_test_data.py > /tmp/seed.sql && mysql crmeb < /tmp/seed.sql"
echo "  4) CRMEB_DB_PASSWORD=\$CRMEB_DB_PASSWORD python3 customize_h5.py"
echo "  5) .venv/bin/python agent_demo.py start fee_reminder"
echo "完成。详细步骤与踩坑记录见 deploy/README.md"
