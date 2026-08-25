<template>
  <div class="login-page">
    <div class="login-panel">
      <div class="panel-left">
        <div class="left-overlay"></div>
        <div class="left-content">
          <div class="left-logo">
            <span class="left-logo-icon">⚖️</span>
            <h1>律智云</h1>
          </div>
          <p class="left-desc">AI 驱动的法律科技平台<br/>让每一起案件都更有力量</p>
          <div class="left-features">
            <div class="left-feat"><span>✓</span> 智能法律检索与分析</div>
            <div class="left-feat"><span>✓</span> AI 文书一键生成</div>
            <div class="left-feat"><span>✓</span> 案件全生命周期管理</div>
          </div>
        </div>
      </div>
      <div class="panel-right">
        <div class="form-wrapper">
          <h2 class="form-title">登录</h2>
          <p class="form-sub">选择身份，进入您的工作空间</p>

          <el-tabs v-model="activeTab" class="login-tabs">
            <el-tab-pane label="普通用户" name="user" />
            <el-tab-pane label="律师" name="lawyer" />
            <el-tab-pane label="管理员" name="admin" />
          </el-tabs>

          <el-form
            ref="formRef"
            :model="form"
            :rules="rules"
            @submit.prevent="handleLogin"
          >
            <el-form-item prop="phone">
              <el-input
                v-model="form.phone"
                placeholder="手机号"
                :prefix-icon="Phone"
                size="large"
                maxlength="11"
              />
            </el-form-item>
            <el-form-item prop="password">
              <el-input
                v-model="form.password"
                type="password"
                placeholder="密码"
                :prefix-icon="Lock"
                size="large"
                show-password
                @keyup.enter="handleLogin"
              />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" size="large" :loading="loading" class="submit-btn" @click="handleLogin">
                登 录
              </el-button>
            </el-form-item>
          </el-form>

          <div class="form-footer">
            <router-link to="/register">没有账号？立即注册 →</router-link>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { Phone, Lock } from '@element-plus/icons-vue'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const route = useRoute()
const authStore = useAuthStore()

const formRef = ref<FormInstance>()
const loading = ref(false)
const activeTab = ref('user')

const form = reactive({ phone: '', password: '' })

const rules: FormRules = {
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' },
  ],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 8, message: '密码至少8位', trigger: 'blur' },
  ],
}

async function handleLogin() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    loading.value = true
    try {
      await authStore.login(form.phone, form.password)
      ElMessage.success('登录成功')
      const role = authStore.user?.role
      const redirect = (route.query.redirect as string) || (
        role === 'LAWYER' ? '/lawyer/dashboard' :
        role === 'ADMIN' ? '/admin/users' : '/user/home'
      )
      router.push(redirect)
    } catch (error: any) {
      ElMessage.error(error?.message || '登录失败，请稍后重试')
    } finally { loading.value = false }
  })
}
</script>

<style lang="scss" scoped>
.login-page {
  min-height: calc(100vh - 136px);
  display: flex;
  align-items: center;
  justify-content: center;
}

.login-panel {
  display: flex;
  width: 880px;
  min-height: 540px;
  border-radius: 20px;
  overflow: hidden;
  box-shadow: 0 20px 60px rgba(0,0,0,0.12), 0 0 0 1px rgba(0,0,0,0.04);
}

// ── Left: Brand ──
.panel-left {
  flex: 0 0 400px;
  position: relative;
  background: linear-gradient(160deg, #0c1422 0%, #161e30 40%, #1a2744 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  overflow: hidden;
}

.left-overlay {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(circle at 80% 20%, rgba(184,150,62,0.15) 0%, transparent 50%),
    radial-gradient(circle at 20% 80%, rgba(76,110,245,0.1) 0%, transparent 50%);
}

.left-content {
  position: relative;
  text-align: center;
  padding: 40px;
}

.left-logo {
  .left-logo-icon { font-size: 48px; display: block; margin-bottom: 12px; }
  h1 { font-size: 32px; color: #d4b96a; letter-spacing: 4px; font-weight: 700; margin: 0; }
}

.left-desc {
  margin-top: 20px;
  font-size: 14px;
  color: #8893aa;
  line-height: 1.8;
}

.left-features {
  margin-top: 32px;
  text-align: left;
  display: inline-flex;
  flex-direction: column;
  gap: 12px;

  .left-feat {
    color: #6b7a90;
    font-size: 13px;
    span { color: #d4b96a; margin-right: 8px; }
  }
}

// ── Right: Form ──
.panel-right {
  flex: 1;
  background: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  padding: 40px;
}

.form-wrapper {
  width: 100%;
  max-width: 340px;

  .form-title { font-size: 22px; font-weight: 700; color: #1e1e2e; margin: 0 0 4px; }
  .form-sub { font-size: 13px; color: #9a9ab0; margin: 0 0 24px; }
}

.login-tabs {
  margin-bottom: 20px;
}

.submit-btn {
  width: 100%;
  height: 44px;
  font-size: 15px;
  letter-spacing: 4px;
}

.form-footer {
  text-align: center;
  margin-top: 20px;
  a { color: #4c6ef5; font-size: 13px; font-weight: 500; }
}
</style>
