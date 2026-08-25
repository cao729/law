#!/usr/bin/env bash
# ============================================================
# 律智云 LawCloud — Ubuntu 22.04 一键自动化部署脚本
# 技术栈: Vue 3 + FastAPI  前后端分离
# ============================================================
set -euo pipefail

# -------------------- 颜色输出 --------------------
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info()  { echo -e "${BLUE}[INFO]${NC}  $*"; }
log_ok()    { echo -e "${GREEN}[ OK ]${NC}  $*"; }
log_warn()  { echo -e "${YELLOW}[WARN]${NC}  $*"; }
log_error() { echo -e "${RED}[ERR ]${NC}  $*"; exit 1; }
log_step()  { echo -e "\n${GREEN}============================================${NC}"; echo -e "${GREEN}>>> $*${NC}"; echo -e "${GREEN}============================================${NC}"; }

# -------------------- 变量定义 --------------------
PROJECT_DIR="/data/my-project"
BACKEND_DIR="${PROJECT_DIR}/backend"
FRONTEND_DIR="${PROJECT_DIR}/frontend"
VENV_DIR="${BACKEND_DIR}/.venv"
SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
TARBALL="${SCRIPT_DIR}/project.tar.gz"

SERVICE_NAME="lawcloud-backend"
SERVICE_FILE="/etc/systemd/system/${SERVICE_NAME}.service"

NGINX_CONF="/etc/nginx/sites-available/lawcloud"
NGINX_CONF_LINK="/etc/nginx/sites-enabled/lawcloud"

# -------------------- 权限检查 --------------------
if [[ $EUID -ne 0 ]]; then
    log_error "请使用 root 权限执行此脚本：sudo bash deploy.sh"
fi

log_ok "脚本启动，工作目录: ${SCRIPT_DIR}"

# ============================================================
# 第 1 步：替换 apt 系统源为阿里云镜像
# ============================================================
log_step "第 1 步：配置 apt 阿里云镜像源"

if ! grep -q "mirrors.aliyun.com" /etc/apt/sources.list 2>/dev/null; then
    log_info "正在备份原 sources.list ..."
    cp /etc/apt/sources.list /etc/apt/sources.list.bak."$(date +%Y%m%d%H%M%S)"

    log_info "正在替换为阿里云镜像源 ..."
    cat > /etc/apt/sources.list <<'SOURCES'
deb https://mirrors.aliyun.com/ubuntu/ jammy main restricted universe multiverse
deb https://mirrors.aliyun.com/ubuntu/ jammy-security main restricted universe multiverse
deb https://mirrors.aliyun.com/ubuntu/ jammy-updates main restricted universe multiverse
deb https://mirrors.aliyun.com/ubuntu/ jammy-backports main restricted universe multiverse
deb https://mirrors.aliyun.com/ubuntu/ jammy-proposed main restricted universe multiverse
SOURCES

    log_info "正在更新 apt 索引 ..."
    apt-get update -y || log_error "apt update 失败，请检查网络或镜像源配置"
    log_ok "apt 阿里云镜像源配置完成"
else
    log_ok "apt 已是阿里云镜像源，跳过"
fi

# ============================================================
# 第 2 步：安装系统基础工具
# ============================================================
log_step "第 2 步：安装系统基础工具"

apt-get install -y \
    git \
    vim \
    curl \
    wget \
    unzip \
    build-essential \
    libssl-dev \
    libffi-dev \
    python3-dev \
    || log_error "系统工具安装失败"

log_ok "系统基础工具安装完成"

# ============================================================
# 第 3 步：安装 Python 3.10 运行环境
# ============================================================
log_step "第 3 步：安装 Python 3.10 运行环境"

# Ubuntu 22.04 自带 Python 3.10，安装 venv 和 pip 即可
apt-get install -y \
    python3.10 \
    python3.10-venv \
    python3-pip \
    || log_error "Python3.10 安装失败"

# 验证 Python 版本
PYTHON_VER=$(python3 --version 2>&1)
log_info "Python 版本: ${PYTHON_VER}"

# 配置 pip 清华镜像源（全局）
log_info "正在配置 pip 清华镜像源 ..."
mkdir -p /etc/pip
cat > /etc/pip.conf <<'PIPCONF'
[global]
index-url = https://pypi.tuna.tsinghua.edu.cn/simple
trusted-host = pypi.tuna.tsinghua.edu.cn
PIPCONF

python3 -m pip install --upgrade pip || log_warn "pip 升级失败，继续执行"
log_ok "Python 3.10 环境安装完成"

# ============================================================
# 第 4 步：安装 Node.js 18 LTS
# ============================================================
log_step "第 4 步：安装 Node.js 18 LTS"

if command -v node &>/dev/null; then
    NODE_VER=$(node --version 2>&1)
    log_info "当前 Node.js 版本: ${NODE_VER}"
    if [[ "$NODE_VER" == v18.* ]]; then
        log_ok "Node.js 18 已安装，跳过"
    else
        log_warn "已安装 Node.js ${NODE_VER}，非 v18，将覆盖安装"
        INSTALL_NODE=true
    fi
else
    INSTALL_NODE=true
fi

if [[ "${INSTALL_NODE:-false}" == "true" ]]; then
    log_info "正在通过 NodeSource 安装 Node.js 18 LTS ..."
    curl -fsSL https://deb.nodesource.com/setup_18.x | bash -
    apt-get install -y nodejs || log_error "Node.js 18 安装失败"
    log_ok "Node.js 18 安装完成"
fi

# 配置 npm 淘宝镜像源
log_info "正在配置 npm 淘宝镜像源 ..."
npm config set registry https://registry.npmmirror.com
npm config set disturl https://registry.npmmirror.com/-/binary/node/

NODE_VER=$(node --version 2>&1)
NPM_VER=$(npm --version 2>&1)
log_ok "Node.js: ${NODE_VER}  |  npm: ${NPM_VER}"

# ============================================================
# 第 5 步：创建项目目录 & 解压项目文件
# ============================================================
log_step "第 5 步：创建项目目录 & 解压项目文件"

if [[ ! -f "${TARBALL}" ]]; then
    log_error "未找到项目压缩包: ${TARBALL}"
fi

log_info "正在创建项目目录: ${PROJECT_DIR}"
mkdir -p "${PROJECT_DIR}"

log_info "正在解压 ${TARBALL} 到 ${PROJECT_DIR} ..."
tar -xzf "${TARBALL}" -C "${PROJECT_DIR}" || log_error "解压失败"

# 验证解压后的目录结构
if [[ ! -d "${BACKEND_DIR}" ]]; then
    log_error "解压后未找到 backend 目录，请检查压缩包结构"
fi
if [[ ! -d "${FRONTEND_DIR}" ]]; then
    log_error "解压后未找到 frontend 目录，请检查压缩包结构"
fi

log_ok "项目文件解压完成"

# ============================================================
# 第 6 步：检查并提示 .env 配置文件
# ============================================================
log_step "第 6 步：检查环境变量配置"

if [[ ! -f "${PROJECT_DIR}/.env" ]]; then
    if [[ -f "${PROJECT_DIR}/.env.production.example" ]]; then
        log_warn "未找到 .env 文件，正在从 .env.production.example 复制模板 ..."
        cp "${PROJECT_DIR}/.env.production.example" "${PROJECT_DIR}/.env"
        log_warn "================================================"
        log_warn " 请立即编辑 .env 文件，填入真实的数据库密码、"
        log_warn " JWT 密钥、第三方 API 密钥等信息！"
        log_warn ""
        log_warn " 编辑命令: vim ${PROJECT_DIR}/.env"
        log_warn "================================================"
    else
        log_error "未找到 .env 或 .env.production.example 文件，后端无法启动"
    fi
else
    log_ok ".env 配置文件已存在"
fi

# ============================================================
# 第 7 步：后端 — 创建虚拟环境 & 安装 Python 依赖
# ============================================================
log_step "第 7 步：后端 — 创建虚拟环境 & 安装依赖"

log_info "正在创建 Python 虚拟环境: ${VENV_DIR}"
python3 -m venv "${VENV_DIR}" || log_error "虚拟环境创建失败"

# 激活虚拟环境并安装依赖
# shellcheck disable=SC1091
source "${VENV_DIR}/bin/activate"

if [[ ! -f "${BACKEND_DIR}/requirements.txt" ]]; then
    log_error "未找到 ${BACKEND_DIR}/requirements.txt"
fi

# 先升级基础工具（使用清华源）
log_info "正在升级 pip / setuptools / wheel ..."
pip install --upgrade pip setuptools wheel 2>/dev/null || true

log_info "正在安装后端 Python 依赖（使用清华镜像源）..."
# 某些包可能需要系统级编译依赖（如 libmysqlclient）
apt-get install -y pkg-config libmariadb-dev 2>/dev/null || true

pip install -r "${BACKEND_DIR}/requirements.txt" || log_error "后端 Python 依赖安装失败"

deactivate
log_ok "后端 Python 依赖安装完成"

# ============================================================
# 第 8 步：后端 — 创建上传目录
# ============================================================
log_info "正在创建上传文件目录 ..."
mkdir -p "${BACKEND_DIR}/uploads"
chmod 755 "${BACKEND_DIR}/uploads"
log_ok "上传目录创建完成: ${BACKEND_DIR}/uploads"

# ============================================================
# 第 9 步：后端 — 配置 systemd 服务（端口 8000，开机自启）
# ============================================================
log_step "第 9 步：后端 — 配置 systemd 服务"

log_info "正在创建 systemd 服务文件: ${SERVICE_FILE}"
cat > "${SERVICE_FILE}" <<SYSTEMD
[Unit]
Description=律智云 LawCloud Backend API
After=network.target network-online.target
Wants=network-online.target

[Service]
Type=simple
User=root
Group=root
WorkingDirectory=${BACKEND_DIR}
Environment=PATH=${VENV_DIR}/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
ExecStart=${VENV_DIR}/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal

# 安全限制（按需调整）
LimitNOFILE=65536
LimitNPROC=32768

[Install]
WantedBy=multi-user.target
SYSTEMD

log_info "正在重载 systemd 配置 ..."
systemctl daemon-reload || log_error "systemd 重载失败"

log_info "正在启用 ${SERVICE_NAME} 开机自启 ..."
systemctl enable "${SERVICE_NAME}" || log_error "systemd 启用失败"

log_ok "systemd 服务配置完成"

# ============================================================
# 第 10 步：前端 — 安装 npm 依赖 & 构建
# ============================================================
log_step "第 10 步：前端 — 安装依赖 & 构建"

cd "${FRONTEND_DIR}"

log_info "正在安装前端 npm 依赖（使用 npm 淘宝镜像源）..."
npm install || log_error "前端 npm 依赖安装失败"

log_info "正在构建前端生产包 ..."
# 若 vue-tsc 类型检查过严导致构建失败，可回退为仅 vite build
npm run build 2>&1 | tee /tmp/frontend-build.log || {
    log_warn "完整构建（含类型检查）失败，尝试跳过类型检查仅打包..."
    npx vite build || log_error "前端构建失败"
}

# 验证构建产物
if [[ ! -f "${FRONTEND_DIR}/dist/index.html" ]]; then
    log_error "前端构建失败: dist/index.html 不存在"
fi
log_ok "前端构建完成: ${FRONTEND_DIR}/dist/"

# ============================================================
# 第 11 步：安装 & 配置 Nginx
# ============================================================
log_step "第 11 步：配置 Nginx 反向代理 & 静态资源托管"

# 确保 Nginx 已安装
apt-get install -y nginx || log_error "Nginx 安装失败"

# 将构建产物复制到 Nginx 托管目录
NGINX_HTML_DIR="/var/www/lawcloud"
log_info "正在复制前端静态文件到 Nginx 托管目录: ${NGINX_HTML_DIR}"
rm -rf "${NGINX_HTML_DIR}"
cp -r "${FRONTEND_DIR}/dist" "${NGINX_HTML_DIR}"
chown -R www-data:www-data "${NGINX_HTML_DIR}" 2>/dev/null || true
log_ok "静态文件复制完成"

# 移除默认站点
rm -f /etc/nginx/sites-enabled/default

# 创建 Nginx 站点配置
log_info "正在创建 Nginx 站点配置: ${NGINX_CONF}"
cat > "${NGINX_CONF}" <<'NGINXCONF'
server {
    listen 80;
    server_name _;

    # 访问日志
    access_log /var/log/nginx/lawcloud-access.log;
    error_log  /var/log/nginx/lawcloud-error.log;

    # 上传限制
    client_max_body_size 50m;

    # Gzip 压缩
    gzip on;
    gzip_min_length 1k;
    gzip_comp_level 6;
    gzip_types text/plain text/css application/json application/javascript text/xml application/xml;
    gzip_vary on;

    # ==================== 前端静态文件 ====================
    root /var/www/lawcloud;

    # SPA 回退：找不到文件返回 index.html
    location / {
        try_files $uri $uri/ /index.html;
    }

    # 带 hash 的静态资源长缓存
    location /assets/ {
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # ==================== API 反向代理 ====================
    location /api/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
        proxy_connect_timeout 60s;
    }

    # ==================== 上传文件代理 ====================
    location /uploads/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
    }

    # ==================== WebSocket 代理 ====================
    location /ws/ {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_read_timeout 86400s;
    }

    # ==================== 健康检查 ====================
    location /health {
        proxy_pass http://127.0.0.1:8000/health;
        proxy_set_header Host $host;
        access_log off;
    }
}
NGINXCONF

# 启用站点
ln -sf "${NGINX_CONF}" "${NGINX_CONF_LINK}"

log_info "正在测试 Nginx 配置 ..."
nginx -t || log_error "Nginx 配置有语法错误，请检查 ${NGINX_CONF}"

log_ok "Nginx 配置完成"

# ============================================================
# 第 12 步：设置文件权限
# ============================================================
log_step "第 12 步：设置项目目录权限"

chown -R root:root "${PROJECT_DIR}"
chmod -R 755 "${PROJECT_DIR}"
# .env 可能含敏感信息，限制读取权限
chmod 600 "${PROJECT_DIR}/.env" 2>/dev/null || true
log_ok "文件权限设置完成"

# ============================================================
# 第 13 步：启动所有服务
# ============================================================
log_step "第 13 步：启动所有服务"

# 启动后端
log_info "正在启动后端服务 ${SERVICE_NAME} ..."
systemctl restart "${SERVICE_NAME}" || log_error "后端服务启动失败"

# 等待后端就绪
sleep 3

# 启动 Nginx
log_info "正在启动 Nginx ..."
systemctl restart nginx || systemctl start nginx || log_error "Nginx 启动失败"

systemctl enable nginx || log_warn "Nginx 开机自启设置失败"

log_ok "所有服务启动完成"

# ============================================================
# 第 14 步：验证服务状态
# ============================================================
log_step "第 14 步：验证服务运行状态"

FAIL_FLAG=0

echo ""
echo "---------------------------------------------------"

# 验证后端 systemd 服务
if systemctl is-active --quiet "${SERVICE_NAME}"; then
    log_ok "后端服务 (${SERVICE_NAME}) — 运行中 ✓"
else
    FAIL_FLAG=1
    log_error "后端服务 (${SERVICE_NAME}) — 未运行 ✗"
fi

# 验证后端端口
sleep 2
if ss -tlnp | grep -q ":8000 "; then
    log_ok "后端端口 8000 — 监听中 ✓"
else
    FAIL_FLAG=1
    log_warn "后端端口 8000 — 未监听 ✗"
fi

# 验证后端 Health API
if curl -sf http://127.0.0.1:8000/health > /dev/null 2>&1; then
    HEALTH_RESPONSE=$(curl -s http://127.0.0.1:8000/health)
    log_ok "后端 Health API — 响应正常: ${HEALTH_RESPONSE} ✓"
else
    FAIL_FLAG=1
    log_warn "后端 Health API — 无响应 ✗（数据库未就绪时可能暂时不可用）"
fi

# 验证 Nginx
if systemctl is-active --quiet nginx; then
    log_ok "Nginx 服务 — 运行中 ✓"
else
    FAIL_FLAG=1
    log_error "Nginx 服务 — 未运行 ✗"
fi

# 验证 Nginx 端口
if ss -tlnp | grep -q ":80 "; then
    log_ok "Nginx 端口 80 — 监听中 ✓"
else
    FAIL_FLAG=1
    log_warn "Nginx 端口 80 — 未监听 ✗"
fi

# 验证前端页面
if curl -sf http://127.0.0.1/ > /dev/null 2>&1; then
    log_ok "前端页面 — 可访问 ✓"
else
    FAIL_FLAG=1
    log_warn "前端页面 — 无响应 ✗"
fi

echo "---------------------------------------------------"

if [[ ${FAIL_FLAG} -eq 0 ]]; then
    echo ""
    echo -e "${GREEN}╔══════════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}║                                                  ║${NC}"
    echo -e "${GREEN}║      🎉  部署成功！所有服务运行正常！            ║${NC}"
    echo -e "${GREEN}║                                                  ║${NC}"
    echo -e "${GREEN}║      前端地址:  http://$(hostname -I | awk '{print $1}')              ║${NC}"
    echo -e "${GREEN}║      后端 API:   http://$(hostname -I | awk '{print $1}'):8000        ║${NC}"
    echo -e "${GREEN}║      Health:     http://$(hostname -I | awk '{print $1}')/health       ║${NC}"
    echo -e "${GREEN}║                                                  ║${NC}"
    echo -e "${GREEN}╚══════════════════════════════════════════════════╝${NC}"
    echo ""
else
    log_warn "部分服务未能通过验证，请检查日志："
    echo "  - 后端日志:    journalctl -u ${SERVICE_NAME} -f"
    echo "  - Nginx 日志:  tail -f /var/log/nginx/lawcloud-error.log"
    echo "  - 系统日志:    journalctl -xe"
fi

echo ""
echo -e "${BLUE}============================================${NC}"
echo -e "${BLUE}  常用管理命令：${NC}"
echo -e "${BLUE}    重启后端:    systemctl restart ${SERVICE_NAME}${NC}"
echo -e "${BLUE}    重启 Nginx:  systemctl restart nginx${NC}"
echo -e "${BLUE}    查看后端日志: journalctl -u ${SERVICE_NAME} -f${NC}"
echo -e "${BLUE}    查看错误日志: journalctl -u ${SERVICE_NAME} -p 3${NC}"
echo -e "${BLUE}============================================${NC}"

exit ${FAIL_FLAG}
