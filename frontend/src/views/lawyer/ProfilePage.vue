<template>
  <div class="profile-page">
    <h2>个人主页设置</h2>

    <!-- Avatar -->
    <el-card class="mb-lg">
      <template #header><strong>头像设置</strong></template>
      <div class="avatar-section">
        <el-avatar :size="80" :src="form.avatar_url" icon="UserFilled" />
        <input type="file" ref="avatarInput" accept="image/*" style="display:none" @change="uploadAvatar" />
        <el-button size="small" class="ml-md" @click="($refs.avatarInput as HTMLInputElement).click()">上传头像</el-button>
      </div>
    </el-card>

    <el-card class="mb-lg">
      <template #header><strong>基本信息</strong></template>
      <el-form :model="form" label-width="100px">
        <el-row :gutter="20">
          <el-col :span="12">
            <el-form-item label="真实姓名">
              <el-input v-model="form.real_name" placeholder="与执业证一致" />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="执业年限">
              <el-input-number v-model="form.practice_years" :min="0" :max="50" />
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item label="执业类型">
          <el-radio-group v-model="form.lawyer_type">
            <el-radio value="INDIVIDUAL">个体律师</el-radio>
            <el-radio value="FIRM_TEAM">律所团队</el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="所属律所" v-if="form.lawyer_type === 'FIRM_TEAM'">
          <el-select v-model="form.firm_id" placeholder="选择律所" style="width:100%">
            <el-option v-for="f in firmOptions" :key="f.id" :label="f.name" :value="f.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="擅长领域">
          <el-select v-model="form.specialties" multiple filterable placeholder="选择擅长领域" style="width:100%">
            <el-option v-for="s in specialtyOptions" :key="s" :label="s" :value="s" />
          </el-select>
        </el-form-item>
        <el-form-item label="电话公开">
          <el-switch v-model="form.homepage_phone_public" active-text="公开" inactive-text="隐藏" />
        </el-form-item>
        <el-form-item label="个人简介">
          <el-input v-model="form.bio" type="textarea" :rows="4" placeholder="介绍执业经历和专业特长" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <!-- 代表性案例 -->
    <el-card class="mb-lg">
      <template #header>
        <div class="card-header">
          <strong>代表性案例</strong>
          <el-button size="small" type="primary" @click="addCase">+ 添加案例</el-button>
        </div>
      </template>
      <div v-if="repCases.length === 0" style="color:#999;text-align:center;padding:20px">暂无案例，点击上方按钮添加</div>
      <div v-for="(c, idx) in repCases" :key="idx" class="rep-case-item">
        <el-input v-model="c.name" placeholder="案例名称" style="width:40%;margin-right:8px" />
        <el-input v-model="c.description" placeholder="案例简要描述" style="width:45%;margin-right:8px" />
        <el-button link type="danger" size="small" @click="repCases.splice(idx,1)">删除</el-button>
      </div>
    </el-card>

    <el-dialog v-model="showVerifyDialog" title="律师实名认证" width="480px">
      <el-form :model="verifyForm" label-width="100px">
        <el-form-item label="真实姓名" required>
          <el-input v-model="verifyForm.real_name" placeholder="与执业证一致" />
        </el-form-item>
        <el-form-item label="执业证号" required>
          <el-input v-model="verifyForm.cert_number" placeholder="律师执业证编号" />
        </el-form-item>
        <el-form-item label="执业年限">
          <el-input-number v-model="form.practice_years" :min="0" :max="50" />
        </el-form-item>
        <el-form-item label="擅长领域">
          <el-select v-model="form.specialties" multiple filterable placeholder="选择擅长领域" style="width:100%">
            <el-option v-for="s in specialtyOptions" :key="s" :label="s" :value="s" />
          </el-select>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showVerifyDialog = false">取消</el-button>
        <el-button type="primary" :loading="submitting" @click="handleSubmitVerify">提交认证</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { useLawyerStore } from '@/stores/lawyer'
import client from '@/api/client'

const store = useLawyerStore()
const saving = ref(false)
const submitting = ref(false)
const showVerifyDialog = ref(false)

const specialtyOptions = [
  '婚姻家事', '刑事辩护', '合同纠纷', '劳动仲裁', '交通事故',
  '知识产权', '公司法务', '房产纠纷', '金融证券', '行政诉讼',
  '涉外法律', '环境能源', '医疗纠纷', '建设工程', '税务筹划',
]

const form = reactive({
  real_name: '', practice_years: 0, specialties: [] as string[],
  lawyer_type: 'INDIVIDUAL', homepage_phone_public: false, bio: '', avatar_url: '', firm_id: null as number | null,
})

const firmOptions = ref<any[]>([])

async function fetchFirms() {
  try {
    const res = await client.get('/lawyers/firms')
    firmOptions.value = res.data || []
  } catch { firmOptions.value = [] }
}

const avatarInput = ref<HTMLInputElement>()
const repCases = ref<{ name: string; description: string }[]>([])

const verifyForm = reactive({
  real_name: '', cert_number: '',
  id_card_front: '', id_card_back: '', license_photo: '',
})

function addCase() { repCases.value.push({ name: '', description: '' }) }

async function uploadAvatar(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  const formData = new FormData()
  formData.append('file', file)
  const token = localStorage.getItem('access_token')
  try {
    const res = await fetch('/api/v1/upload', { method: 'POST', headers: token ? { Authorization:'Bearer '+token } : {}, body: formData })
    const json = await res.json()
    if (json?.data?.url) {
      form.avatar_url = json.data.url
      ElMessage.success('头像上传成功，请保存')
    }
  } catch { ElMessage.error('上传失败') }
}

onMounted(async () => {
  await store.fetchProfile()
  fetchFirms()
  if (store.profile) {
    Object.assign(form, {
      real_name: store.profile.real_name ?? '',
      practice_years: store.profile.practice_years ?? 0,
      specialties: store.profile.specialties ?? [],
      lawyer_type: store.profile.lawyer_type ?? 'INDIVIDUAL',
      homepage_phone_public: store.profile.homepage_phone_public ?? false,
      bio: store.profile.bio ?? '',
      avatar_url: store.profile.avatar_url ?? '',
      firm_id: store.profile.firm?.id ?? null,
    })
    repCases.value = (store.profile.representative_cases || []).map((c: any) =>
      typeof c === 'string' ? { name: c, description: '' } : { name: c.name || '', description: c.description || '' }
    )
  }
})

async function handleSave() {
  saving.value = true
  try {
    await store.updateProfile({ ...form, representative_cases: repCases.value })
    await store.fetchProfile()
    ElMessage.success('保存成功')
  } finally { saving.value = false }
}

async function handleSubmitVerify() {
  if (!verifyForm.real_name || !verifyForm.cert_number) return ElMessage.warning('请填写完整信息')
  submitting.value = true
  try {
    await store.submitVerification({ ...verifyForm, ...form })
    ElMessage.success('认证已通过' + (store.profile?.verify_status === 'APPROVED' ? '' : '，请等待审核'))
    showVerifyDialog.value = false
    await store.fetchProfile()
  } finally { submitting.value = false }
}
</script>

<style lang="scss" scoped>
.mb-lg { margin-bottom: $spacing-lg; }
.card-header { display: flex; justify-content: space-between; align-items: center; }
.rep-case-item { display: flex; align-items: center; margin-bottom: 8px; }
</style>
