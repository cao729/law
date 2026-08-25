<template>
  <div class="lawyer-layout">
    <!-- Sci‑fi animated background -->
    <div class="sci-bg">
      <div class="sci-orb orb-1"></div>
      <div class="sci-orb orb-2"></div>
      <div class="sci-orb orb-3"></div>
      <div class="sci-grid"></div>
      <div class="sci-scan"></div>
    </div>
    <el-container>
      <!-- Sidebar -->
      <el-aside width="240px" class="lawyer-sidebar">
        <div class="sidebar-glow"></div>
        <div class="sidebar-brand">
          <router-link to="/lawyer/dashboard" class="brand-link">
            <div class="brand-icon-box">
              <span class="brand-icon">⚖️</span>
            </div>
            <div class="brand-text-group">
              <span class="brand-text">律智云</span>
              <span class="brand-sub">律师工作台</span>
            </div>
          </router-link>
        </div>

        <div class="sidebar-divider"></div>

        <el-menu
          :default-active="activeMenu"
          router
          background-color="transparent"
          text-color="#8893aa"
          active-text-color="#d4b96a"
        >
          <el-menu-item index="/lawyer/dashboard">
            <el-icon><DataBoard /></el-icon>
            <span>工作台首页</span>
          </el-menu-item>
          <el-menu-item index="/lawyer/cases">
            <el-icon><Folder /></el-icon>
            <span>案件管理</span>
          </el-menu-item>
          <el-menu-item index="/lawyer/documents">
            <el-icon><Document /></el-icon>
            <span>文书工作台</span>
          </el-menu-item>
          <el-menu-item index="/lawyer/consultations">
            <el-icon><ChatDotRound /></el-icon>
            <span>咨询工单</span>
          </el-menu-item>
          <el-menu-item v-if="lawyerStore.profile?.lawyer_type === 'FIRM_TEAM'" index="/lawyer/team">
            <el-icon><UserFilled /></el-icon>
            <span>团队协作</span>
          </el-menu-item>
          <el-menu-item index="/lawyer/billing">
            <el-icon><Wallet /></el-icon>
            <span>订单计费</span>
          </el-menu-item>
          <el-menu-item index="/lawyer/analytics">
            <el-icon><TrendCharts /></el-icon>
            <span>数据看板</span>
          </el-menu-item>
          <el-menu-item index="/lawyer/messages">
            <el-icon><Bell /></el-icon>
            <span>消息中心</span>
          </el-menu-item>
          <el-menu-item index="/lawyer/knowledge">
            <el-icon><Collection /></el-icon>
            <span>知识库检索</span>
          </el-menu-item>
          <el-menu-item index="/lawyer/profile">
            <el-icon><User /></el-icon>
            <span>个人设置</span>
          </el-menu-item>
        </el-menu>

        <div class="sidebar-footer">
          <div class="ai-status-card">
            <div class="ai-pulse-ring">
              <div class="ai-pulse-core"></div>
            </div>
            <div class="ai-status-text">
              <span class="ai-label">AI 引擎</span>
              <span class="ai-state">运行中</span>
            </div>
          </div>
        </div>
      </el-aside>

      <!-- Main -->
      <el-container>
        <el-header class="lawyer-topbar">
          <div class="topbar-left">
            <div class="breadcrumb-current">{{ pageTitle }}</div>
          </div>
          <div class="topbar-right">
            <el-badge :value="authStore.unreadCount" :hidden="!authStore.unreadCount" @click="$router.push('/lawyer/messages')">
              <div class="icon-btn">
                <el-icon :size="20"><Bell /></el-icon>
              </div>
            </el-badge>
            <el-dropdown trigger="click">
              <div class="user-chip">
                <el-avatar :size="34" :src="lawyerAvatar" />
                <div class="user-chip-text">
                  <span class="user-chip-name">{{ lawyerName }}</span>
                  <span class="user-chip-role">执业律师</span>
                </div>
                <el-icon class="user-chip-arrow"><ArrowDown /></el-icon>
              </div>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item @click="$router.push('/lawyer/profile')">
                    <el-icon><User /></el-icon>个人设置
                  </el-dropdown-item>
                  <el-dropdown-item divided @click="handleLogout">
                    <el-icon><SwitchButton /></el-icon>退出登录
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
        </el-header>
        <el-main class="lawyer-content">
          <router-view />
        </el-main>
      </el-container>
    </el-container>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { useLawyerStore } from '@/stores/lawyer'
import {
  DataBoard, Folder, Document, ChatDotRound,
  UserFilled, Wallet, TrendCharts, Bell, Collection, User,
  ArrowDown, SwitchButton
} from '@element-plus/icons-vue'

const route = useRoute()
const authStore = useAuthStore()
const lawyerStore = useLawyerStore()

const activeMenu = computed(() => route.path)

const pageTitles: Record<string, string> = {
  '/lawyer/dashboard': '工作台首页',
  '/lawyer/cases': '案件管理',
  '/lawyer/documents': '文书工作台',
  '/lawyer/consultations': '咨询工单',
  '/lawyer/team': '团队协作',
  '/lawyer/billing': '订单计费',
  '/lawyer/analytics': '数据看板',
  '/lawyer/messages': '消息中心',
  '/lawyer/knowledge': '知识库检索',
  '/lawyer/profile': '个人设置',
}
const pageTitle = computed(() => pageTitles[route.path] || '')

const lawyerName = computed(() => {
  return lawyerStore.profile?.real_name || authStore.user?.phone || '律师'
})
const lawyerAvatar = computed(() => lawyerStore.profile?.avatar_url || '')

function handleLogout() { authStore.logout() }

onMounted(() => {
  authStore.fetchUnreadCount()
  lawyerStore.fetchProfile()
})
</script>

<style lang="scss" scoped>
// ═══════════════════════════ Layout Base ═══════════════════════════
.lawyer-layout {
  min-height: 100vh;
  background: #0a0f18;
  position: relative;
}

// ═══════════════════════════ Sci‑fi Animated Background ═══════════════════════════
.sci-bg {
  position: fixed;
  inset: 0;
  pointer-events: none;
  z-index: 0;
  overflow: hidden;
}

// Floating energy orbs
.sci-orb {
  position: absolute;
  border-radius: 50%;
  filter: blur(100px);
  opacity: 0.28;
  animation-timing-function: ease-in-out;
  animation-iteration-count: infinite;
}

.orb-1 {
  width: 420px; height: 420px;
  background: radial-gradient(circle, rgba(184,150,62,0.5) 0%, transparent 70%);
  top: -10%; left: 5%;
  animation: orb-drift-1 18s infinite;
}

.orb-2 {
  width: 350px; height: 350px;
  background: radial-gradient(circle, rgba(76,110,245,0.45) 0%, transparent 70%);
  top: 40%; right: -5%;
  animation: orb-drift-2 22s infinite;
}

.orb-3 {
  width: 280px; height: 280px;
  background: radial-gradient(circle, rgba(121,80,242,0.35) 0%, transparent 70%);
  bottom: -10%; left: 35%;
  animation: orb-drift-3 20s infinite;
}

@keyframes orb-drift-1 {
  0%, 100% { transform: translate(0, 0) scale(1); }
  33% { transform: translate(80px, 40px) scale(1.1); }
  66% { transform: translate(-30px, -20px) scale(0.9); }
}

@keyframes orb-drift-2 {
  0%, 100% { transform: translate(0, 0) scale(1); }
  33% { transform: translate(-60px, -50px) scale(1.15); }
  66% { transform: translate(40px, 30px) scale(0.85); }
}

@keyframes orb-drift-3 {
  0%, 100% { transform: translate(0, 0) scale(1); }
  50% { transform: translate(50px, -60px) scale(1.2); }
}

// Geometric grid overlay
.sci-grid {
  position: absolute;
  inset: 0;
  opacity: 0.06;
  background-image:
    linear-gradient(rgba(184,150,62,0.4) 1px, transparent 1px),
    linear-gradient(90deg, rgba(184,150,62,0.4) 1px, transparent 1px);
  background-size: 60px 60px;
  animation: grid-pulse 8s ease-in-out infinite;
}

@keyframes grid-pulse {
  0%, 100% { opacity: 0.04; }
  50% { opacity: 0.09; }
}

// Horizontal scan line
.sci-scan {
  position: absolute;
  left: 0; right: 0;
  height: 2px;
  background: linear-gradient(90deg, transparent, rgba(184,150,62,0.25), transparent);
  animation: scan-down 6s linear infinite;
  opacity: 0.5;
}

@keyframes scan-down {
  0% { top: -2px; }
  100% { top: 100%; }
}

// ═══════════════════════════ Sidebar ═══════════════════════════
.lawyer-sidebar {
  position: relative;
  z-index: 2;
  background: linear-gradient(180deg, #0c1422 0%, #101a2b 40%, #0d1524 100%);
  display: flex;
  flex-direction: column;
  overflow-y: auto;
  border-right: 1px solid rgba(255,255,255,0.05);
}

.sidebar-glow {
  position: absolute;
  top: -80px;
  right: -40px;
  width: 160px;
  height: 160px;
  border-radius: 50%;
  background: radial-gradient(circle, rgba(184,150,62,0.12) 0%, transparent 70%);
  pointer-events: none;
}

.sidebar-brand {
  padding: 20px 20px 16px;

  .brand-link {
    display: flex;
    align-items: center;
    gap: 12px;
    text-decoration: none;
  }

  .brand-icon-box {
    width: 40px;
    height: 40px;
    border-radius: 10px;
    background: linear-gradient(135deg, rgba(184,150,62,0.2), rgba(184,150,62,0.05));
    border: 1px solid rgba(184,150,62,0.25);
    display: flex;
    align-items: center;
    justify-content: center;

    .brand-icon { font-size: 20px; }
  }

  .brand-text-group {
    display: flex;
    flex-direction: column;

    .brand-text {
      font-size: 16px;
      font-weight: 700;
      color: #fff;
      letter-spacing: 2px;
    }
    .brand-sub {
      font-size: 10px;
      color: #6b7a90;
      letter-spacing: 1px;
    }
  }
}

.sidebar-divider {
  height: 1px;
  margin: 0 20px 8px;
  background: linear-gradient(90deg, rgba(184,150,62,0.3), transparent);
}

// ── Menu ──
:deep(.el-menu) {
  border-right: none;
  padding: 4px 0;
  flex: 1;

  .el-menu-item {
    height: 42px;
    line-height: 42px;
    margin: 2px 12px;
    border-radius: 8px;
    font-size: 13px;
    color: #8893aa;
    transition: all 0.2s ease;
    position: relative;

    &:hover {
      background: rgba(255,255,255,0.03) !important;
      color: #bcc3d2;
    }

    &.is-active {
      background: linear-gradient(135deg, rgba(184,150,62,0.15), rgba(184,150,62,0.04)) !important;
      color: #d4b96a !important;
      font-weight: 600;
      box-shadow: 0 0 16px rgba(184,150,62,0.08) inset;

      &::before {
        content: '';
        position: absolute;
        left: -4px;
        top: 10px;
        bottom: 10px;
        width: 3px;
        border-radius: 0 3px 3px 0;
        background: $primary-color;
        box-shadow: 0 0 8px rgba(184,150,62,0.4);
      }

      .el-icon { color: #d4b96a; }
    }
  }
}

// ── Footer ──
.sidebar-footer {
  padding: 12px 16px;
  border-top: 1px solid rgba(255,255,255,0.05);

  .ai-status-card {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px 12px;
    border-radius: 8px;
    background: rgba(76,110,245,0.06);
    border: 1px solid rgba(76,110,245,0.1);
  }

  .ai-pulse-ring {
    width: 28px;
    height: 28px;
    border-radius: 50%;
    background: rgba(76,110,245,0.15);
    display: flex;
    align-items: center;
    justify-content: center;
    animation: ring-pulse 2s ease-in-out infinite;
  }

  .ai-pulse-core {
    width: 8px;
    height: 8px;
    border-radius: 50%;
    background: #4c6ef5;
    box-shadow: 0 0 8px rgba(76,110,245,0.6);
  }

  .ai-status-text {
    display: flex;
    flex-direction: column;

    .ai-label { font-size: 10px; color: #6b7a90; letter-spacing: 1px; }
    .ai-state { font-size: 11px; color: #4c6ef5; font-weight: 600; }
  }
}

@keyframes ring-pulse {
  0%, 100% { box-shadow: 0 0 0 0 rgba(76,110,245,0.3); }
  50% { box-shadow: 0 0 0 6px rgba(76,110,245,0); }
}

// ═══════════════════════════ Top Bar ═══════════════════════════
.lawyer-topbar {
  position: relative;
  z-index: 2;
  background: rgba(255,255,255,0.85);
  backdrop-filter: blur(12px);
  -webkit-backdrop-filter: blur(12px);
  border-bottom: 1px solid rgba(0,0,0,0.05);
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  height: 60px;

  .topbar-left {
    .breadcrumb-current {
      font-size: 13px;
      color: #5c5c7a;
      font-weight: 500;
    }
  }

  .topbar-right {
    display: flex;
    align-items: center;
    gap: 16px;
  }

  .icon-btn {
    width: 36px;
    height: 36px;
    border-radius: 8px;
    display: flex;
    align-items: center;
    justify-content: center;
    cursor: pointer;
    color: #5c5c7a;
    transition: all 0.2s;

    &:hover {
      background: rgba(0,0,0,0.04);
      color: #1e1e2e;
    }
  }

  .user-chip {
    display: flex;
    align-items: center;
    gap: 10px;
    cursor: pointer;
    padding: 4px 10px 4px 4px;
    border-radius: 10px;
    transition: all 0.2s;

    &:hover {
      background: rgba(0,0,0,0.03);
    }

    .user-chip-text {
      display: flex;
      flex-direction: column;

      .user-chip-name {
        font-size: 13px;
        font-weight: 600;
        color: #1e1e2e;
        line-height: 1.2;
      }
      .user-chip-role {
        font-size: 10px;
        color: #9a9ab0;
        line-height: 1.2;
      }
    }

    .user-chip-arrow {
      color: #9a9ab0;
      font-size: 12px;
    }
  }
}

// ═══════════════════════════ Content ═══════════════════════════
.lawyer-content {
  position: relative;
  z-index: 1;
  background: transparent;
  min-height: calc(100vh - 60px);
  padding: 0;

  // Cards float above the dark sci‑fi background
  :deep(.el-card) {
    background: rgba(255,255,255,0.95);
    backdrop-filter: blur(8px);
    border: 1px solid rgba(255,255,255,0.1);
  }

  :deep(.el-table) {
    --el-table-bg-color: rgba(255,255,255,0.95);
    --el-table-tr-bg-color: rgba(255,255,255,0.95);
  }

  :deep(.el-table th.el-table__cell) {
    background: rgba(255,255,255,0.85) !important;
  }
}
</style>
