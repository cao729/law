<template>
  <div class="page-container">
    <h2>运营配置</h2>

    <!-- System Overview -->
    <el-row :gutter="16" class="cards-row">
      <el-col :span="6" v-for="card in statsCards" :key="card.label">
        <el-card shadow="hover" class="stat-card">
          <div class="stat-inner">
            <div class="stat-value">{{ card.value }}</div>
            <div class="stat-label">{{ card.label }}</div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="20" class="mt-lg">
      <!-- Plan Management -->
      <el-col :span="14">
        <el-card>
          <template #header>
            <div class="section-header">
              <strong>订阅套餐管理</strong>
              <el-button size="small" type="primary" @click="showPlanDialog = true; editingPlan = null">
                <el-icon><Plus /></el-icon> 新增套餐
              </el-button>
            </div>
          </template>
          <el-table :data="plans" stripe size="small" v-loading="loadingPlans">
            <el-table-column prop="name" label="套餐名称" width="120" />
            <el-table-column prop="tier" label="等级" width="80">
              <template #default="{ row }">
                <el-tag :type="row.tier === 'ENTERPRISE' ? 'warning' : row.tier === 'PRO' ? 'primary' : 'info'" size="small">
                  {{ row.tier }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="price" label="价格" width="80">
              <template #default="{ row }">¥{{ row.price }}</template>
            </el-table-column>
            <el-table-column prop="doc_gen_limit" label="文书/次" width="80" />
            <el-table-column prop="case_limit" label="案件容量" width="80" />
            <el-table-column prop="member_limit" label="协作人数" width="80" />
            <el-table-column prop="duration_days" label="天数" width="60" />
            <el-table-column prop="is_active" label="状态" width="80">
              <template #default="{ row }">
                <el-switch
                  :model-value="row.is_active"
                  @change="(v: boolean | string | number) => togglePlan(row.id, Boolean(v))"
                  size="small"
                />
              </template>
            </el-table-column>
            <el-table-column label="操作" width="100">
              <template #default="{ row }">
                <el-button link type="primary" size="small" @click="editPlan(row)">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>

      <!-- Recent Audit Logs -->
      <el-col :span="10">
        <el-card>
          <template #header><strong>最近操作日志</strong></template>
          <div v-if="auditLogs.length" class="audit-list">
            <div v-for="log in auditLogs" :key="log.id" class="audit-item">
              <div class="audit-action">
                <el-tag :type="log.action === 'DELETE' ? 'danger' : log.action === 'CREATE' ? 'success' : 'info'" size="small">
                  {{ log.action }}
                </el-tag>
                <span class="audit-target">{{ log.target_name || (log.target_type + '#' + log.target_id) }}</span>
              </div>
              <div class="audit-meta">
                <span>{{ log.operator_name || ('ID:'+log.operator_id) }}</span>
                <span>{{ formatDate(log.created_at) }}</span>
              </div>
            </div>
          </div>
          <el-empty v-else description="暂无操作记录" :image-size="60" />
        </el-card>
      </el-col>
    </el-row>

    <!-- Plan Edit Dialog -->
    <el-dialog v-model="showPlanDialog" :title="editingPlan ? '编辑套餐' : '新增套餐'" width="500px">
      <el-form :model="planForm" label-width="100px">
        <el-form-item label="套餐名称" required>
          <el-input v-model="planForm.name" />
        </el-form-item>
        <el-form-item label="等级" required>
          <el-select v-model="planForm.tier" style="width:100%">
            <el-option label="基础版 (BASIC)" value="BASIC" />
            <el-option label="专业版 (PRO)" value="PRO" />
            <el-option label="企业版 (ENTERPRISE)" value="ENTERPRISE" />
          </el-select>
        </el-form-item>
        <el-form-item label="价格" required>
          <el-input-number v-model="planForm.price" :min="0" :precision="2" style="width:100%" />
        </el-form-item>
        <el-form-item label="原价">
          <el-input-number v-model="planForm.original_price" :min="0" :precision="2" style="width:100%" />
        </el-form-item>
        <el-form-item label="文书生成次数">
          <el-input-number v-model="planForm.doc_gen_limit" :min="0" style="width:100%" />
        </el-form-item>
        <el-form-item label="案件容量">
          <el-input-number v-model="planForm.case_limit" :min="0" style="width:100%" />
        </el-form-item>
        <el-form-item label="协作人数">
          <el-input-number v-model="planForm.member_limit" :min="1" style="width:100%" />
        </el-form-item>
        <el-form-item label="有效天数">
          <el-input-number v-model="planForm.duration_days" :min="1" style="width:100%" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input v-model="planForm.description" type="textarea" :rows="2" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showPlanDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingPlan" @click="handleSavePlan">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import client from '@/api/client'

const plans = ref<any[]>([])
const auditLogs = ref<any[]>([])
const loadingPlans = ref(false)
const savingPlan = ref(false)
const showPlanDialog = ref(false)
const editingPlan = ref<any>(null)

const statsCards = reactive([
  { label: '注册用户', value: 0 },
  { label: '认证律师', value: 0 },
  { label: '律所数量', value: 0 },
  { label: '活跃套餐', value: 0 },
])

const planForm = reactive({
  name: '', tier: 'BASIC', price: 0, original_price: undefined as number | undefined,
  doc_gen_limit: 20, case_limit: 50, member_limit: 3, duration_days: 365, description: '',
})

function formatDate(iso: string) {
  return iso?.slice(0, 16).replace('T', ' ') || ''
}

async function fetchStats() {
  try {
    const [usersRes, lawyersRes, firmsRes, plansRes] = await Promise.all([
      client.get('/admin/users', { params: { page_size: 1 } }),
      client.get('/admin/lawyers', { params: { status: 'APPROVED', page_size: 1 } }),
      client.get('/admin/firms', { params: { page_size: 1 } }),
      client.get('/orders/plans'),
    ])
    statsCards[0].value = usersRes.data?.total || 0
    statsCards[1].value = lawyersRes.data?.total || 0
    statsCards[2].value = firmsRes.data?.total || 0
    statsCards[3].value = (plansRes.data || []).filter((p: any) => p.is_active).length
  } catch { /* ignore */ }
}

async function fetchPlans() {
  loadingPlans.value = true
  try {
    const res = await client.get('/orders/plans')
    plans.value = res.data || []
  } finally { loadingPlans.value = false }
}

async function fetchAuditLogs() {
  try {
    const res = await client.get('/compliance/audit-logs', { params: { page_size: 10 } })
    auditLogs.value = res.data?.items || []
  } catch { /* ignore */ }
}

async function togglePlan(planId: number, active: boolean) {
  await client.put(`/admin/plans/${planId}`, { is_active: active })
  ElMessage.success(active ? '已上架' : '已下架')
  await fetchPlans()
}

function editPlan(row: any) {
  editingPlan.value = row
  Object.assign(planForm, {
    name: row.name, tier: row.tier, price: row.price,
    original_price: row.original_price, doc_gen_limit: row.doc_gen_limit,
    case_limit: row.case_limit, member_limit: row.member_limit,
    duration_days: row.duration_days, description: row.description || '',
  })
  showPlanDialog.value = true
}

async function handleSavePlan() {
  savingPlan.value = true
  try {
    if (editingPlan.value) {
      await client.put(`/admin/plans/${editingPlan.value.id}`, planForm)
    } else {
      await client.post('/orders/plans', planForm)
    }
    ElMessage.success('已保存')
    showPlanDialog.value = false
    await fetchPlans()
  } finally { savingPlan.value = false }
}

onMounted(() => {
  fetchStats()
  fetchPlans()
  fetchAuditLogs()
})
</script>

<style lang="scss" scoped>
.cards-row { margin-bottom: $spacing-lg; }
.stat-card { text-align: center; }
.stat-inner { padding: $spacing-sm 0; }
.stat-value { font-size: 32px; font-weight: 700; color: $primary-color; }
.stat-label { font-size: $font-size-sm; color: $text-secondary; margin-top: 4px; }

.section-header { display: flex; justify-content: space-between; align-items: center; }

.audit-list { }
.audit-item {
  padding: $spacing-sm 0; border-bottom: 1px solid $border-color;
  &:last-child { border-bottom: none; }
}
.audit-action { display: flex; align-items: center; gap: $spacing-sm; }
.audit-target { font-weight: 600; font-size: $font-size-sm; }
.audit-meta { display: flex; justify-content: space-between; font-size: $font-size-xs; color: $text-secondary; margin-top: 4px; }

.mt-lg { margin-top: $spacing-lg; }
</style>
