<template>
  <div class="result-page">
    <el-card class="result-card">
      <div v-if="status === 'success'" class="result-content">
        <el-icon :size="64" color="#67c23a"><SuccessFilled /></el-icon>
        <h2>支付成功</h2>
        <div v-if="paidPlan.name" class="plan-summary">
          <span class="summary-label">已开通套餐</span>
          <strong>{{ paidPlan.name }}</strong>
          <small v-if="paidPlan.endDate">有效期至 {{ paidPlan.endDate }}</small>
        </div>
        <p>您的订单已支付成功，即将跳转到订单与计费...</p>
        <el-button type="primary" @click="goHome">查看当前套餐</el-button>
      </div>
      <div v-else-if="status === 'pending'" class="result-content">
        <el-icon :size="64" color="#e6a23c"><WarningFilled /></el-icon>
        <h2>支付处理中</h2>
        <p>如果已付款但未到账，请手动确认</p>
        <el-button type="primary" :loading="checking" @click="checkPayment">确认支付</el-button>
      </div>
      <div v-else class="result-content">
        <el-icon :size="64" color="#f56c6c"><CircleCloseFilled /></el-icon>
        <h2>支付失败</h2>
        <p>{{ msg || '支付未成功，请重试' }}</p>
        <el-button @click="goBack">返回重试</el-button>
      </div>
    </el-card>
  </div>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import { SuccessFilled, WarningFilled, CircleCloseFilled } from '@element-plus/icons-vue'
import client from '@/api/client'

const route = useRoute()
const router = useRouter()
const status = ref('pending')
const msg = ref('')
const checking = ref(false)
const orderNo = ref((route.query.out_trade_no as string) || localStorage.getItem('pending_order') || '')
const paidPlan = ref({ name: '', endDate: '' })

async function refreshPaidPlan(fallbackName = '') {
  const subRes = await client.get('/orders/subscription')
  if (subRes?.data?.has_subscription) {
    paidPlan.value = {
      name: subRes.data.plan_name || fallbackName,
      endDate: subRes.data.end_date?.slice(0, 10) || '',
    }
  } else if (fallbackName) {
    paidPlan.value = { name: fallbackName, endDate: '' }
  }
}

async function checkPayment() {
  if (!orderNo.value) { ElMessage.warning('缺少订单号'); return }
  checking.value = true
  try {
    const res = await client.post(`/orders/check/${orderNo.value}`)
    if (res.success && res.data?.status === 'PAID') {
      status.value = 'success'
      await refreshPaidPlan(res.data?.plan_name || '')
      localStorage.removeItem('pending_order')
      ElMessage.success(res.message || '支付已确认！')
      setTimeout(() => router.push('/lawyer/billing'), 3000)
    } else {
      status.value = 'pending'
      msg.value = (res as any).message || '订单未支付'
      ElMessage.info(msg.value)
    }
  } catch {
    status.value = 'fail'
    msg.value = '检查失败，请重试'
    ElMessage.error('检查失败，请重试')
  } finally { checking.value = false }
}

onMounted(() => {
  const s = route.query.status || route.query.trade_status || ''
  if (orderNo.value) {
    checkPayment()
  } else if (s === 'TRADE_CLOSED' || s === 'fail') {
    status.value = 'fail'
    msg.value = '交易已关闭'
  } else {
    status.value = 'pending'
  }
})

function goHome() { router.push('/lawyer/billing') }
function goBack() { router.push('/lawyer/billing') }
</script>

<style lang="scss" scoped>
.result-page { display:flex; justify-content:center; align-items:center; min-height:60vh; }
.result-card { width:420px; text-align:center; padding:40px; }
.result-content { display:flex; flex-direction:column; align-items:center; gap:16px; }
.plan-summary {
  width: 100%;
  padding: 14px 16px;
  border: 1px solid #d8ead8;
  background: #f4fbf4;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.summary-label { color: $text-secondary; font-size: $font-size-xs; }
.plan-summary strong { color: $success-color; font-size: $font-size-lg; }
.plan-summary small { color: $text-secondary; }
h2 { margin:0; }
p { color:$text-secondary; margin:0; }
</style>
