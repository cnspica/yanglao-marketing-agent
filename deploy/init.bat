@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
rem ============================================================
rem 养老营销通用智能体 · 测试版一键初始化（Windows）
rem 用法：copy deploy\.env.example .env 修改口令后，运行 deploy\init.bat
rem 前置：git / Docker Desktop / Node 20+ / pnpm 8 / Go 1.22 / Python 3.12
rem ============================================================
cd /d "%~dp0.."
set ROOT=%cd%

if not exist .env (
  echo 缺少 .env，请先 copy deploy\.env.example .env 并修改口令
  exit /b 1
)
for /f "usebackq tokens=1,* delims==" %%a in (".env") do (
  if not "%%a"=="" if not "%%a:~0,1"=="#" set "%%a=%%b"
)
for /f "usebackq tokens=1,* delims==" %%a in ("deploy\versions.lock") do (
  if not "%%a"=="" if not "%%a:~0,1"=="#" set "%%a=%%b"
)

echo == 1/7 拉取上游底座（锁定版本）==
if not exist vendor mkdir vendor
call :clone_pin %CRMEB_REPO% %CRMEB_COMMIT% vendor\crmeb
call :clone_pin %OPENSCRM_REPO% %OPENSCRM_COMMIT% vendor\openscrm-api-server
call :clone_pin %POSTER_REPO% %POSTER_COMMIT% vendor\vue-fabric-editor

echo == 2/7 应用养老定制补丁 ==
powershell -NoProfile -Command ^
  "(Get-Content vendor\crmeb\frontend\uni-app\.env.development) -replace 'UNI_APP_API_URL = .*','UNI_APP_API_URL = http://localhost:%CRMEB_PORT%' | Set-Content vendor\crmeb\frontend\uni-app\.env.development"
if not exist vendor\vue-fabric-editor\public\templates\yanglao mkdir vendor\vue-fabric-editor\public\templates\yanglao
copy /y poster-templates\*.json vendor\vue-fabric-editor\public\templates\yanglao\ >nul

echo == 3/7 CRMEB 底座（官方 Docker）==
echo 请确认 Docker Desktop 已启动；官方 compose 口令须与 .env 对齐
pushd vendor\crmeb
docker compose up -d --build
popd

echo == 4/7 构建前端（后台 / H5 / 海报编辑器）==
pushd vendor\crmeb\frontend\admin
call npm install --no-audit --no-fund
call npm run build
popd
pushd vendor\crmeb\frontend\uni-app
call npm install --no-audit --no-fund
call npm run build:h5
popd
pushd vendor\vue-fabric-editor
call pnpm install
call pnpm build
popd

echo == 5/7 OpenSCRM 编译 ==
pushd vendor\openscrm-api-server
set GOPROXY=https://goproxy.cn,direct
go build -o openscrm-server.exe .
popd
echo 请按 deploy\README.md 填写 vendor\openscrm-api-server\conf\config.yaml 后启动 openscrm-server.exe

echo == 6/7 智能体环境 ==
python -m venv .venv
call .venv\Scripts\activate.bat
pip install -r requirements.txt

echo == 7/7 初始化数据（后端起来后执行）==
echo   1) 登录后台改默认口令 admin/crmeb.com
echo   2) POST /adminapi/module/install 依次装 product_normal product_virtual user_signin channel/h5
echo   3) python seed_test_data.py ^> seed.sql 后导入 MySQL crmeb 库
echo   4) set CRMEB_DB_PASSWORD 后运行 python customize_h5.py
echo   5) python agent_demo.py start fee_reminder
echo 完成。详细步骤见 deploy\README.md
exit /b 0

:clone_pin
if not exist "%3\.git" git clone %1 %3
git -C %3 fetch --depth 1 origin %2
git -C %3 checkout -q %2
exit /b 0
