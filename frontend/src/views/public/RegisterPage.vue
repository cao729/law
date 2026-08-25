<template>
  <div class="register-page">
    <div class="register-panel">
      <div class="panel-left">
        <div class="left-overlay"></div>
        <div class="left-content">
          <div class="left-logo">
            <span class="left-logo-icon">⚖️</span>
            <h1>律智云</h1>
          </div>
          <p class="left-desc">注册即享<br/>AI 智能法律服务</p>
          <div class="left-features">
            <div class="left-feat"><span>✓</span> 免费注册，即刻使用</div>
            <div class="left-feat"><span>✓</span> AI 智能法律助手</div>
            <div class="left-feat"><span>✓</span> 海量法规案例检索</div>
            <div class="left-feat"><span>✓</span> 律师在线咨询服务</div>
          </div>
        </div>
      </div>
      <div class="panel-right">
        <div class="form-wrapper">
          <h2 class="form-title">创建账号</h2>
          <p class="form-sub">填写信息，开启法律科技之旅</p>

          <el-form ref="formRef" :model="form" :rules="rules">
            <el-form-item prop="phone">
              <el-input v-model="form.phone" placeholder="手机号" size="large" maxlength="11" />
            </el-form-item>

            <el-form-item prop="smsCode">
              <div class="sms-row">
                <el-input v-model="form.smsCode" placeholder="验证码" size="large" maxlength="6" />
                <el-button :disabled="smsCooldown > 0" @click="sendSMS" class="sms-btn" size="large">
                  {{ smsCooldown > 0 ? `${smsCooldown}s` : '获取验证码' }}
                </el-button>
              </div>
            </el-form-item>

            <el-form-item prop="password">
              <el-input v-model="form.password" type="password" placeholder="密码（8位以上，含字母和数字）" size="large" show-password />
            </el-form-item>

            <el-form-item prop="role">
              <el-radio-group v-model="form.role">
                <el-radio value="USER">普通用户</el-radio>
                <el-radio value="LAWYER">律师</el-radio>
              </el-radio-group>
            </el-form-item>

            <el-form-item>
              <el-button type="primary" size="large" :loading="loading" class="submit-btn" @click="handleRegister">
                注 册
              </el-button>
            </el-form-item>
          </el-form>

          <div class="form-footer">
            <router-link to="/login">已有账号？立即登录 →</router-link>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { authAPI } from '@/api/modules/auth'
import { useAuthStore } from '@/stores/auth'

const router = useRouter()
const authStore = useAuthStore()
const formRef = ref<FormInstance>()
const loading = ref(false)
const smsCooldown = ref(0)

const form = reactive({
  phone: '',
  smsCode: '',
  password: '',
  role: 'USER',
})

const rules: FormRules = {
  phone: [
    { required: true, message: '请输入手机号', trigger: 'blur' },
    { pattern: /^1[3-9]\d{9}$/, message: '请输入正确的手机号', trigger: 'blur' },
  ],
  smsCode: [{ required: true, message: '请输入验证码', trigger: 'blur' }],
  password: [
    { required: true, message: '请输入密码', trigger: 'blur' },
    { min: 8, message: '密码至少8位', trigger: 'blur' },
    { pattern: /[A-Za-z]/, message: '密码必须包含字母', trigger: 'blur' },
    { pattern: /\d/, message: '密码必须包含数字', trigger: 'blur' },
  ],
  role: [{ required: true, message: '请选择注册身份', trigger: 'change' }],
}

async function sendSMS() {
  if (!/^1[3-9]\d{9}$/.test(form.phone)) {
    ElMessage.warning('请先输入正确的手机号')
    return
  }
  try {
    const res = await authAPI.sendSMS({ phone: form.phone })
    if (!res?.success) {
      ElMessage.error(res?.message || (res as any)?.detail || '验证码发送失败')
      return
    }
    ElMessage.success('验证码已发送')
    smsCooldown.value = 60
    const timer = setInterval(() => { smsCooldown.value--; if (smsCooldown.value <= 0) clearInterval(timer) }, 1000)
  } catch (error: any) {
    ElMessage.error(error?.message || '验证码发送失败')
  }
}

async function handleRegister() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    loading.value = true
    try {
      await authStore.register({
        phone: form.phone, sms_code: form.smsCode,
        password: form.password, role: form.role,
      })
      ElMessage.success('注册成功')
      router.push(authStore.user?.role === 'LAWYER' ? '/lawyer/dashboard' : '/user/home')
    } catch (error: any) {
      ElMessage.error(error?.message || '注册失败，请稍后重试')
    } finally { loading.value = false }
  })
}
</script>

<style lang="scss" scoped>
.register-page {
  min-height: calc(100vh - 136px);
  display: flex;
  align-items: center;
  justify-content: center;
}

.register-panel {
  display: flex;
  width: 900px;
  min-height: 580px;
  border-radius: 20px;
  overflow: hidden;
  box-shadow: 0 20px 60px rgba(0,0,0,0.12), 0 0 0 1px rgba(0,0,0,0.04);
}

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
    radial-gradient(circle at 80% 20%, rgba(76,110,245,0.15) 0%, transparent 50%),
    radial-gradient(circle at 20% 80%, rgba(184,150,62,0.12) 0%, transparent 50%);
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
    span { color: #4c6ef5; margin-right: 8px; }
  }
}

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
  max-width: 350px;
  .form-title { font-size: 22px; font-weight: 700; color: #1e1e2e; margin: 0 0 4px; }
  .form-sub { font-size: 13px; color: #9a9ab0; margin: 0 0 24px; }
}

.sms-row {
  display: flex;
  gap: 12px;
  .sms-btn { flex-shrink: 0; }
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
