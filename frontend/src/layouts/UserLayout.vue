<template>
  <div class="user-layout">
    <header class="user-header">
      <router-link to="/" class="brand">
        <span class="brand-mark">律</span>
        <span class="brand-copy">
          <strong>律智云</strong>
          <small>LawCloud</small>
        </span>
      </router-link>

      <nav class="nav-strip" aria-label="用户导航">
        <router-link
          v-for="item in navItems"
          :key="item.path"
          :to="item.path"
          class="nav-item"
          :class="{ active: isActive(item.path) }"
        >
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
        </router-link>
      </nav>

      <div class="header-actions">
        <el-button class="assistant-shortcut" type="primary" @click="$router.push('/user/home')">
          <el-icon><Service /></el-icon>
          AI 咨询
        </el-button>

        <el-dropdown trigger="click">
          <button class="user-trigger" type="button">
            <el-avatar :size="34" :src="authStore.user?.avatar_url">
              {{ avatarText }}
            </el-avatar>
            <span>{{ userPhone }}</span>
            <el-icon><ArrowDown /></el-icon>
          </button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item @click="$router.push('/user/settings')">
                <el-icon><Setting /></el-icon>
                个人设置
              </el-dropdown-item>
              <el-dropdown-item divided @click="handleLogout">
                <el-icon><SwitchButton /></el-icon>
                退出登录
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </div>
    </header>

    <main class="user-main">
      <router-view />
    </main>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute } from 'vue-router'
import {
  ArrowDown,
  ChatLineRound,
  Collection,
  Document,
  Files,
  Search,
  Service,
  Setting,
  Star,
  SwitchButton,
} from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const route = useRoute()
const authStore = useAuthStore()

const navItems = [
  { path: '/user/home', label: 'AI 法律助手', icon: ChatLineRound },
  { path: '/user/lawyers', label: '找律师', icon: Search },
  { path: '/user/consultations', label: '我的咨询', icon: Collection },
  { path: '/user/documents', label: '我的文书', icon: Document },
  { path: '/user/knowledge', label: '知识库', icon: Files },
  { path: '/user/favorites', label: '收藏', icon: Star },
]

const userPhone = computed(() => {
  const phone = authStore.user?.phone ?? ''
  return phone ? `${phone.slice(0, 3)}****${phone.slice(7)}` : '用户'
})

const avatarText = computed(() => userPhone.value.slice(0, 1))

function isActive(path: string) {
  return route.path === path || route.path.startsWith(`${path}/`)
}

function handleLogout() {
  authStore.logout()
}
</script>

<style lang="scss" scoped>
.user-layout {
  min-height: 100vh;
  color: #1d2433;
  background:
    linear-gradient(135deg, rgba(248, 250, 252, 0.96), rgba(239, 244, 249, 0.96)),
    linear-gradient(90deg, rgba(184, 150, 62, 0.08), rgba(45, 140, 130, 0.08));
}

.user-header {
  position: sticky;
  top: 0;
  z-index: 30;
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 20px;
  min-height: 68px;
  padding: 10px 28px;
  border-bottom: 1px solid rgba(218, 224, 232, 0.9);
  background: rgba(255, 255, 255, 0.9);
  backdrop-filter: blur(18px);
  box-shadow: 0 12px 26px rgba(18, 25, 38, 0.06);
}

.brand {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  color: inherit;
  text-decoration: none;
  white-space: nowrap;
}

.brand-mark {
  display: inline-flex;
  width: 38px;
  height: 38px;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  color: #fff;
  background: linear-gradient(135deg, #1f2a44 0%, #b8963e 100%);
  font-size: 18px;
  font-weight: 800;
  box-shadow: 0 10px 20px rgba(31, 42, 68, 0.14);
}

.brand-copy {
  display: grid;
  gap: 1px;

  strong {
    font-size: 18px;
    letter-spacing: 0;
  }

  small {
    color: #798399;
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
  }
}

.nav-strip {
  display: flex;
  min-width: 0;
  align-items: center;
  justify-content: center;
  gap: 4px;
  overflow-x: auto;
  scrollbar-width: none;

  &::-webkit-scrollbar {
    display: none;
  }
}

.nav-item {
  display: inline-flex;
  height: 42px;
  align-items: center;
  gap: 7px;
  padding: 0 13px;
  border: 1px solid transparent;
  border-radius: 8px;
  color: #566176;
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
  transition: all 0.18s ease;

  .el-icon {
    font-size: 17px;
  }

  &:hover {
    color: #1f2a44;
    background: rgba(31, 42, 68, 0.06);
  }

  &.active {
    border-color: rgba(184, 150, 62, 0.22);
    color: #8a6d2e;
    background: rgba(184, 150, 62, 0.12);
  }
}

.header-actions {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  white-space: nowrap;
}

.assistant-shortcut {
  border-radius: 8px;
}

.user-trigger {
  display: inline-flex;
  height: 42px;
  align-items: center;
  gap: 9px;
  padding: 4px 10px 4px 5px;
  border: 1px solid rgba(218, 224, 232, 0.95);
  border-radius: 8px;
  color: #263042;
  background: #fff;
  cursor: pointer;
  font-weight: 700;
  box-shadow: 0 8px 18px rgba(18, 25, 38, 0.05);
}

.user-main {
  min-height: calc(100vh - 68px);
  padding: 0 24px 26px;
}

@media (max-width: 1080px) {
  .user-header {
    grid-template-columns: 1fr auto;
  }

  .nav-strip {
    grid-column: 1 / -1;
    grid-row: 2;
    justify-content: flex-start;
  }
}

@media (max-width: 680px) {
  .user-header {
    gap: 12px;
    padding: 10px 14px;
  }

  .brand-copy small,
  .assistant-shortcut {
    display: none;
  }

  .user-trigger span {
    display: none;
  }

  .user-main {
    padding: 0 12px 18px;
  }
}
</style>
