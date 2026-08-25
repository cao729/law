<template>
  <div class="page-container">
    <h2>订单与计费</h2>

    <el-alert v-if="pendingOrderNo" type="warning" :closable="false" class="mb-lg">
      <template #title>
        有待确认的支付订单
        <el-button size="small" type="primary" @click="confirmPayment" style="margin-left:12px">确认支付</el-button>
      </template>
    </el-alert>

    <el-card v-if="currentPlan" class="current-plan-card mb-lg">
      <div class="current-plan-main">
        <div>
          <span class="current-plan-label">当前已购买套餐</span>
          <h3>{{ currentPlan.name }}</h3>
          <p>{{ currentPlan.tierLabel }} · 有效期至 {{ subscriptionEnd || '永久' }}</p>
        </div>
        <el-tag type="success" size="large">已开通</el-tag>
      </div>
    </el-card>

    <el-row :gutter="20">
      <el-col :span="18">
        <el-card>
          <template #header><strong>订阅套餐</strong></template>
          <el-row :gutter="16">
            <el-col :span="8" v-for="plan in plans" :key="plan.id">
              <el-card shadow="hover" class="plan-card" :class="{ 'plan-recommended': plan.tier === 'PRO', 'plan-current': plan.id === activePlanId }">
                <div v-if="plan.tier === 'PRO'" class="plan-badge">🔥 推荐</div>
                <div v-if="plan.id === activePlanId" class="plan-tag">当前套餐</div>
                <h3>{{ plan.name }}</h3>
                <p class="plan-desc">{{ plan.description }}</p>
                <div class="plan-price">
                  <span class="price-original" v-if="plan.original_price">¥{{ plan.original_price }}</span>
                  <span class="price-current">¥{{ plan.price }}</span>
                  <span class="plan-duration">/{{ plan.duration_days }}天</span>
                </div>
                <ul class="plan-features">
                  <li v-for="(f, idx) in parseFeatures(plan.features)" :key="idx">
                    <el-icon color="#67c23a"><Check /></el-icon>
                    {{ f }}
                  </li>
                </ul>
                <el-button
                  :type="plan.tier === 'PRO' ? 'primary' : 'default'"
                  :disabled="plan.id === activePlanId"
                  @click="subscribe(plan.id)"
                  block size="large"
                >
                  {{ plan.id === activePlanId ? '当前套餐' : '立即订阅' }}
                </el-button>
              </el-card>
            </el-col>
          </el-row>
        </el-card>

        <el-card class="mt-lg">
          <template #header><strong>订单记录</strong></template>
          <el-table :data="transactions" stripe size="small" empty-text="暂无订单记录">
            <el-table-column prop="description" label="说明" min-width="180" />
            <el-table-column prop="amount" label="金额" width="100">
              <template #default="{ row }">
                <span :class="row.type === 'CHARGE' ? 'text-danger' : 'text-success'">
                  {{ row.type === 'CHARGE' ? '-' : '+' }}¥{{ row.amount }}
                </span>
              </template>
            </el-table-column>
            <el-table-column prop="created_at" label="时间" width="160">
              <template #default="{ row }">{{ formatTime(row.created_at) }}</template>
            </el-table-column>
            <el-table-column label="发票" width="80">
              <template #default="{ row }">
                <el-button link size="small" @click="downloadInvoice(row)">下载</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>

      <el-col :span="6">
        <el-card>
          <template #header><strong>套餐说明</strong></template>
          <el-collapse>
            <el-collapse-item v-for="item in faq" :key="item.q" :title="item.q">
              <p class="faq-a">{{ item.a }}</p>
            </el-collapse-item>
          </el-collapse>
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { Check } from '@element-plus/icons-vue'
import client from '@/api/client'

const plans = ref<any[]>([])
const transactions = ref<any[]>([])
const activePlanId = ref<number | null>(null)
const currentPlan = ref<any>(null)
const subscriptionEnd = ref('')

const tierLabels: Record<string, string> = {
  BASIC: '基础版',
  PRO: '专业版',
  ENTERPRISE: '企业版',
}

const faq = [
  { q: '如何切换套餐？', a: '直接购买新套餐即可，剩余时长按比例折算' },
  { q: '支持哪些支付方式？', a: '支付宝支付' },
  { q: '可以退款吗？', a: '不可退款' },
]

function parseFeatures(features: any): string[] {
  if (!features) return []
  if (typeof features === 'string') {
    try { return JSON.parse(features) } catch { return [] }
  }
  return Array.isArray(features) ? features : []
}

function formatTime(iso: string) { return iso?.slice(0, 16).replace('T', ' ') || '' }

function downloadInvoice(row: any) {
  const no = row.payment_trade_no || row.id
  const token = localStorage.getItem('access_token')
  fetch(`/api/v1/orders/invoice/${no}`, { headers: token ? { Authorization:'Bearer '+token } : {} })
    .then(r => r.blob()).then(b => {
      const a = document.createElement('a'); a.href = URL.createObjectURL(b); a.download = `invoice_${no}.txt`; a.click()
    })
}

async function fetchData() {
  try {
    const [pRes, tRes, sRes] = await Promise.all([
      client.get('/orders/plans'),
      client.get('/orders/transactions'),
      client.get('/orders/subscription'),
    ])
    plans.value = pRes?.data || []
    transactions.value = tRes?.data?.items || []
    if (sRes?.data?.has_subscription) {
      currentPlan.value = {
        name: sRes.data.plan_name,
        tier: sRes.data.plan_tier,
        tierLabel: tierLabels[sRes.data.plan_tier] || sRes.data.plan_tier || '套餐',
      }
      subscriptionEnd.value = sRes.data.end_date?.slice(0,10) || ''
      activePlanId.value = sRes.data.plan_id || plans.value.find((p: any) => p.name === sRes.data.plan_name)?.id || null
    } else {
      currentPlan.value = null
      subscriptionEnd.value = ''
      activePlanId.value = null
    }
  } catch { plans.value = [] }
}

const pendingOrderNo = ref(localStorage.getItem('pending_order') || '')

async function subscribe(planId: number) {
  try {
    const res = await client.post('/orders/pay', { type: 'SUBSCRIPTION', plan_id: planId, payment_method: 'ALIPAY' })
    if (res?.data?.pay_url) {
      window.open(res.data.pay_url, '_blank')
      pendingOrderNo.value = res.data.order_no
      localStorage.setItem('pending_order', res.data.order_no)
      ElMessage.success('已打开支付宝页面，支付完成后点「确认支付」')
    }
  } catch { /* */ }
}

async function confirmPayment() {
  if (!pendingOrderNo.value) { ElMessage.warning('没有待确认的订单'); return }
  try {
    const res = await client.post(`/orders/check/${pendingOrderNo.value}`)
    if (!res.success || res.data?.status !== 'PAID') {
      ElMessage.warning(res.message || '订单尚未支付成功')
      return
    }
    await fetchData()
    const planName = res.data?.plan_name || currentPlan.value?.name || '套餐'
    ElMessage.success(`支付已确认，已开通 ${planName}`)
    pendingOrderNo.value = ''
    localStorage.removeItem('pending_order')
  } catch { ElMessage.error('确认失败，请先完成支付') }
}

onMounted(fetchData)
</script>

<style lang="scss" scoped>
.mb-lg { margin-bottom: $spacing-lg; }
.mt-lg { margin-top: $spacing-lg; }
.section-h { display: flex; justify-content: space-between; align-items: center; }

.current-plan-card {
  border: 1px solid rgba(103, 194, 58, 0.35);
  background: linear-gradient(180deg, #f7fcf5 0%, #ffffff 100%);
}

.current-plan-main {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;

  h3 {
    margin: 4px 0;
    font-size: 22px;
    color: $success-color;
  }

  p {
    margin: 0;
    color: $text-secondary;
  }
}

.current-plan-label {
  color: $text-secondary;
  font-size: $font-size-xs;
}

.plan-card {
  text-align: center; position: relative; border: 2px solid transparent; transition: all 0.3s;
  h3 { font-size: $font-size-lg; margin-bottom: 4px; }
  .plan-desc { font-size: $font-size-xs; color: $text-secondary; margin: 0 0 $spacing-sm; min-height: 32px; }
  .plan-price {
    margin: $spacing-sm 0;
    .price-original { font-size: $font-size-sm; color: $text-disabled; text-decoration: line-through; margin-right: 6px; }
    .price-current { font-size: 28px; font-weight: 700; color: $danger-color; }
    .plan-duration { font-size: $font-size-xs; color: $text-disabled; }
  }
  .plan-features {
    list-style: none; padding: 0; margin: $spacing-md 0; text-align: left;
    li { padding: 4px 0; font-size: $font-size-sm; color: $text-secondary; display: flex; align-items: center; gap: 4px; }
  }
  .plan-badge {
    position: absolute; top: 0; left: 50%; transform: translate(-50%, -50%);
    background: $warning-color; color: #fff; padding: 2px 16px; border-radius: 10px; font-size: $font-size-xs; font-weight: 600;
  }
  .plan-tag {
    position: absolute; top: 8px; right: 8px;
    background: $success-color; color: #fff; padding: 1px 8px; border-radius: 4px; font-size: 11px;
  }
  &:hover { border-color: $primary-color; }
}
.plan-recommended { border-color: $warning-color !important; }
.faq-a { color: $text-disabled; font-size: $font-size-sm; margin: 0; }
.text-danger { color: $danger-color; }
.text-success { color: $success-color; }
</style>
