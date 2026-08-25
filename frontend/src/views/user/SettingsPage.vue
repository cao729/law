<template>
  <div class="page-container settings-page">
    <h2>个人设置</h2>

    <el-row :gutter="20">
      <el-col :span="14">
        <!-- Basic Info -->
        <el-card class="mb-lg">
          <template #header><strong>基本信息</strong></template>
          <el-form :model="profileForm" label-width="80px">
            <el-form-item label="手机号">
              <el-input :model-value="authStore.user?.phone" disabled />
              <span class="form-hint">手机号注册后不可修改</span>
            </el-form-item>
            <el-form-item label="邮箱">
              <el-input v-model="profileForm.email" placeholder="绑定邮箱用于通知" />
            </el-form-item>
            <el-form-item label="头像">
              <el-avatar :size="64" icon="UserFilled" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="saving" @click="handleSaveProfile">保存</el-button>
            </el-form-item>
          </el-form>
        </el-card>

        <!-- Change Password -->
        <el-card>
          <template #header><strong>修改密码</strong></template>
          <el-form :model="pwdForm" label-width="100px" :rules="pwdRules" ref="pwdFormRef">
            <el-form-item label="原密码" prop="oldPassword">
              <el-input v-model="pwdForm.oldPassword" type="password" show-password placeholder="输入当前密码" />
            </el-form-item>
            <el-form-item label="新密码" prop="newPassword">
              <el-input v-model="pwdForm.newPassword" type="password" show-password placeholder="8-128位，含字母和数字" />
            </el-form-item>
            <el-form-item label="确认新密码" prop="confirmPassword">
              <el-input v-model="pwdForm.confirmPassword" type="password" show-password placeholder="再次输入新密码" />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" :loading="changingPwd" @click="handleChangePwd">修改密码</el-button>
            </el-form-item>
          </el-form>
        </el-card>
      </el-col>

      <!-- Account Info Sidebar -->
      <el-col :span="10">
        <el-card class="mb-lg">
          <template #header><strong>账户信息</strong></template>
          <el-descriptions :column="1" border size="small">
            <el-descriptions-item label="用户ID">{{ authStore.user?.id }}</el-descriptions-item>
            <el-descriptions-item label="手机号">{{ authStore.user?.phone }}</el-descriptions-item>
            <el-descriptions-item label="角色">
              <el-tag size="small">{{ roleLabel }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="注册时间">{{ authStore.user?.created_at?.slice(0,10) }}</el-descriptions-item>
          </el-descriptions>
        </el-card>

        <el-card>
          <template #header><strong>关于律智云</strong></template>
          <p class="about-text">
            律智云是一款一站式法律科技平台，为您提供 AI 法律助手、律师精准匹配、文书智能生成等专业法律服务。
          </p>
          <el-divider />
          <p class="version-text">版本：v0.1.0</p>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { useAuthStore } from '@/stores/auth'
import client from '@/api/client'

const authStore = useAuthStore()
const saving = ref(false)
const changingPwd = ref(false)
const pwdFormRef = ref<FormInstance>()

const roleLabel = computed(() => {
  const r = authStore.user?.role
  return r === 'USER' ? '普通用户' : r === 'LAWYER' ? '律师' : '管理员'
})

const profileForm = reactive({
  email: authStore.user?.email || '',
})

const pwdForm = reactive({
  oldPassword: '',
  newPassword: '',
  confirmPassword: '',
})

const validateConfirm = (_rule: any, value: string, callback: Function) => {
  if (value !== pwdForm.newPassword) {
    callback(new Error('两次密码不一致'))
  } else {
    callback()
  }
}

const pwdRules: FormRules = {
  oldPassword: [{ required: true, message: '请输入原密码', trigger: 'blur' }],
  newPassword: [
    { required: true, message: '请输入新密码', trigger: 'blur' },
    { min: 8, message: '密码至少8位', trigger: 'blur' },
    { pattern: /[A-Za-z]/, message: '必须包含字母', trigger: 'blur' },
    { pattern: /\d/, message: '必须包含数字', trigger: 'blur' },
  ],
  confirmPassword: [
    { required: true, message: '请再次输入新密码', trigger: 'blur' },
    { validator: validateConfirm, trigger: 'blur' },
  ],
}

async function handleSaveProfile() {
  saving.value = true
  try {
    await client.put('/users/profile', {
      email: profileForm.email,
    })
    if (authStore.user) {
      (authStore.user as any).email = profileForm.email
    }
    ElMessage.success('保存成功')
  } finally {
    saving.value = false
  }
}

async function handleChangePwd() {
  if (!pwdFormRef.value) return
  await pwdFormRef.value.validate(async (valid) => {
    if (!valid) return
    changingPwd.value = true
    try {
      await client.put('/users/change-password', {
        old_password: pwdForm.oldPassword,
        new_password: pwdForm.newPassword,
      })
      ElMessage.success('密码修改成功，请重新登录')
      pwdForm.oldPassword = ''
      pwdForm.newPassword = ''
      pwdForm.confirmPassword = ''
      // Auto logout
      setTimeout(() => authStore.logout(), 1500)
    } finally {
      changingPwd.value = false
    }
  })
}
</script>

<style lang="scss" scoped>
.settings-page { max-width: 900px; }
.mb-lg { margin-bottom: $spacing-lg; }
.form-hint { font-size: $font-size-xs; color: $text-disabled; margin-left: $spacing-sm; }
.about-text { color: $text-secondary; font-size: $font-size-sm; line-height: 1.8; }
.version-text { font-size: $font-size-xs; color: $text-disabled; }
</style>
