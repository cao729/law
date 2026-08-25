<template>
  <div class="public-layout">
    <el-header class="public-header">
      <div class="header-content">
        <router-link to="/" class="logo">
          <span class="logo-icon">⚖️</span>
          <span class="logo-text">律智云</span>
          <span class="logo-tagline">AI 驱动的法律科技平台</span>
        </router-link>
        <div class="header-actions">
          <router-link to="/login">
            <el-button text size="default">登录</el-button>
          </router-link>
          <router-link to="/register">
            <el-button type="primary" size="default">免费注册</el-button>
          </router-link>
        </div>
      </div>
    </el-header>
    <main class="public-main">
      <router-view />
    </main>
    <el-footer class="public-footer">
      <p>© 2024 律智云 LawCloud — AI 驱动的法律科技平台</p>
    </el-footer>
  </div>
</template>

<style lang="scss" scoped>
.public-layout {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background: $bg-page;
}

.public-header {
  background: #fff;
  border-bottom: 1px solid $border-light;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.03);
  padding: 0 $spacing-xl;
  height: $header-height;

  .header-content {
    max-width: 1200px;
    margin: 0 auto;
    height: 100%;
    display: flex;
    align-items: center;
    justify-content: space-between;
  }

  .logo {
    text-decoration: none;
    display: flex;
    align-items: center;
    gap: 10px;

    .logo-icon { font-size: 26px; }
    .logo-text {
      font-size: $font-size-lg;
      font-weight: 700;
      color: $primary-color;
      letter-spacing: 1px;
    }
    .logo-tagline {
      font-size: $font-size-xs;
      color: $text-disabled;
      padding-left: 10px;
      border-left: 1px solid $border-color;
    }
  }

  .header-actions {
    display: flex;
    gap: $spacing-md;
    align-items: center;
  }
}

.public-main {
  flex: 1;
  max-width: 1200px;
  width: 100%;
  margin: 0 auto;
  padding: $spacing-xl $spacing-lg;
}

.public-footer {
  text-align: center;
  color: $text-disabled;
  padding: $spacing-lg;
  border-top: 1px solid $border-light;
  font-size: $font-size-sm;
}
</style>
