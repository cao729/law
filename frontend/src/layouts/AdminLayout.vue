<template>
  <div class="admin-layout">
    <div class="sci-bg">
      <div class="sci-orb orb-1"></div>
      <div class="sci-orb orb-2"></div>
      <div class="sci-grid"></div>
      <div class="sci-scan"></div>
    </div>
    <el-container>
      <el-aside width="220px" class="admin-sidebar">
        <div class="sidebar-glow"></div>
        <div class="sidebar-brand">
          <div class="brand-icon-box">
            <span class="brand-icon">⚖️</span>
          </div>
          <div class="brand-text-group">
            <span class="brand-text">律智云</span>
            <span class="brand-sub">管理后台</span>
          </div>
        </div>
        <div class="sidebar-divider"></div>
        <el-menu
          :default-active="activeMenu"
          router
          background-color="transparent"
          text-color="#8893aa"
          active-text-color="#d4b96a"
        >
          <el-menu-item index="/admin/users">
            <el-icon><UserFilled /></el-icon>
            <span>用户管理</span>
          </el-menu-item>
          <el-menu-item index="/admin/lawyers">
            <el-icon><Checked /></el-icon>
            <span>律师认证审核</span>
          </el-menu-item>
          <el-menu-item index="/admin/law-firms">
            <el-icon><OfficeBuilding /></el-icon>
            <span>律所审核</span>
          </el-menu-item>
          <el-menu-item index="/admin/operations">
            <el-icon><Setting /></el-icon>
            <span>运营配置</span>
          </el-menu-item>
        </el-menu>
      </el-aside>
      <el-container>
        <el-header class="admin-topbar">
          <span class="topbar-title">律智云管理后台</span>
          <el-dropdown trigger="click">
            <div class="user-chip">
              <el-avatar :size="34" icon="UserFilled" />
              <span>管理员</span>
            </div>
            <template #dropdown>
              <el-dropdown-item @click="handleLogout">退出登录</el-dropdown-item>
            </template>
          </el-dropdown>
        </el-header>
        <el-main class="admin-content">
          <router-view />
        </el-main>
      </el-container>
    </el-container>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import { useAuthStore } from '@/stores/auth'
import { UserFilled, Checked, OfficeBuilding, Setting } from '@element-plus/icons-vue'

const route = useRoute()
const authStore = useAuthStore()
const activeMenu = computed(() => route.path)
function handleLogout() { authStore.logout() }
</script>

<style lang="scss" scoped>
.admin-layout { min-height: 100vh; background: #0a0f18; position: relative; }

// Sci‑fi animated background
.sci-bg {
  position: fixed; inset: 0; pointer-events: none; z-index: 0; overflow: hidden;
}
.sci-orb {
  position: absolute; border-radius: 50%; filter: blur(100px); opacity: 0.22;
  animation-timing-function: ease-in-out; animation-iteration-count: infinite;
}
.orb-1 {
  width: 380px; height: 380px;
  background: radial-gradient(circle, rgba(184,150,62,0.4) 0%, transparent 70%);
  top: -8%; left: 3%;
  animation: orb-drift-1 18s infinite;
}
.orb-2 {
  width: 300px; height: 300px;
  background: radial-gradient(circle, rgba(76,110,245,0.35) 0%, transparent 70%);
  bottom: 10%; right: -5%;
  animation: orb-drift-2 22s infinite;
}
.sci-grid {
  position: absolute; inset: 0; opacity: 0.05;
  background-image:
    linear-gradient(rgba(184,150,62,0.35) 1px, transparent 1px),
    linear-gradient(90deg, rgba(184,150,62,0.35) 1px, transparent 1px);
  background-size: 60px 60px;
  animation: grid-pulse 8s ease-in-out infinite;
}
.sci-scan {
  position: absolute; left: 0; right: 0; height: 2px;
  background: linear-gradient(90deg, transparent, rgba(184,150,62,0.2), transparent);
  animation: scan-down 6s linear infinite; opacity: 0.4;
}
@keyframes orb-drift-1 {
  0%, 100% { transform: translate(0, 0) scale(1); }
  33% { transform: translate(60px, 30px) scale(1.1); }
  66% { transform: translate(-20px, -20px) scale(0.9); }
}
@keyframes orb-drift-2 {
  0%, 100% { transform: translate(0, 0) scale(1); }
  33% { transform: translate(-40px, -40px) scale(1.15); }
  66% { transform: translate(30px, 20px) scale(0.85); }
}
@keyframes grid-pulse {
  0%, 100% { opacity: 0.04; }
  50% { opacity: 0.08; }
}
@keyframes scan-down {
  0% { top: -2px; }
  100% { top: 100%; }
}

.admin-sidebar {
  position: relative;
  background: linear-gradient(180deg, #0c1422 0%, #101a2b 40%, #0d1524 100%);
  border-right: 1px solid rgba(255,255,255,0.05);

  .sidebar-glow {
    position: absolute;
    top: -60px; right: -30px;
    width: 120px; height: 120px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(184,150,62,0.1) 0%, transparent 70%);
    pointer-events: none;
  }

  .sidebar-brand {
    padding: 18px 18px 14px;
    display: flex;
    align-items: center;
    gap: 10px;
    .brand-icon-box {
      width: 36px; height: 36px;
      border-radius: 9px;
      background: linear-gradient(135deg, rgba(184,150,62,0.2), rgba(184,150,62,0.05));
      border: 1px solid rgba(184,150,62,0.2);
      display: flex; align-items: center; justify-content: center;
      font-size: 18px;
    }
    .brand-text-group {
      display: flex; flex-direction: column;
      .brand-text { font-size: 15px; font-weight: 700; color: #fff; letter-spacing: 2px; }
      .brand-sub { font-size: 10px; color: #6b7a90; letter-spacing: 1px; }
    }
  }

  .sidebar-divider {
    height: 1px;
    margin: 0 18px 6px;
    background: linear-gradient(90deg, rgba(184,150,62,0.3), transparent);
  }
}

:deep(.el-menu) {
  border-right: none;
  padding: 4px 0;
  .el-menu-item {
    height: 42px; line-height: 42px;
    margin: 2px 12px;
    border-radius: 8px;
    font-size: 13px; color: #8893aa;
    transition: all 0.2s;
    &:hover { background: rgba(255,255,255,0.03) !important; color: #bcc3d2; }
    &.is-active {
      background: linear-gradient(135deg, rgba(184,150,62,0.15), rgba(184,150,62,0.04)) !important;
      color: #d4b96a !important;
      font-weight: 600;
      &::before {
        content: '';
        position: absolute; left: -4px; top: 10px; bottom: 10px;
        width: 3px; border-radius: 0 3px 3px 0;
        background: #b8963e;
        box-shadow: 0 0 8px rgba(184,150,62,0.4);
      }
    }
  }
}

.admin-topbar {
  background: rgba(255,255,255,0.85);
  backdrop-filter: blur(12px);
  border-bottom: 1px solid rgba(0,0,0,0.05);
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 24px; height: 60px;
  .topbar-title { font-size: 13px; color: #5c5c7a; font-weight: 500; }
  .user-chip {
    display: flex; align-items: center; gap: 10px;
    cursor: pointer; padding: 4px 10px 4px 4px;
    border-radius: 10px; font-weight: 500;
    transition: background 0.2s;
    &:hover { background: rgba(0,0,0,0.03); }
  }
}

.admin-content {
  position: relative; z-index: 1;
  background: transparent;
  min-height: calc(100vh - 60px);

  :deep(.el-card) {
    background: rgba(255,255,255,0.95);
    backdrop-filter: blur(8px);
  }
}
</style>
