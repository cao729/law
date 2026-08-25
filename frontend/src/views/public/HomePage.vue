<template>
  <div class="home-page">
    <!-- Hero -->
    <section class="hero">
      <div class="hero-glow hero-glow-1"></div>
      <div class="hero-glow hero-glow-2"></div>
      <div class="hero-badge">⚖️ AI 驱动的法律科技平台</div>
      <h1 class="hero-title">让法律服务<br/><span class="hero-highlight">更智能、更简单</span></h1>
      <p class="hero-subtitle">
        律智云为律师提供智能办案工具，为用户连接专业法律服务。<br/>
        人工智能 × 法律专业，重新定义法律服务体验。
      </p>
      <div class="hero-actions">
        <el-button type="primary" size="large" round @click="$router.push('/register')">
          免费注册
        </el-button>
        <el-button size="large" round class="hero-btn-outline" @click="$router.push('/user/lawyers')">
          寻找律师
        </el-button>
      </div>
      <div class="hero-stats">
        <div class="stat-item">
          <span class="stat-number">5,000<span class="stat-plus">+</span></span>
          <span class="stat-label">认证律师</span>
        </div>
        <div class="stat-divider"></div>
        <div class="stat-item">
          <span class="stat-number">100万<span class="stat-plus">+</span></span>
          <span class="stat-label">法律文书</span>
        </div>
        <div class="stat-divider"></div>
        <div class="stat-item">
          <span class="stat-number">50万<span class="stat-plus">+</span></span>
          <span class="stat-label">服务用户</span>
        </div>
      </div>
    </section>

    <!-- Features -->
    <section class="features">
      <div class="section-header">
        <h2 class="section-title">平台核心能力</h2>
        <p class="section-sub">三大支柱，全面赋能法律服务</p>
      </div>
      <el-row :gutter="28">
        <el-col :span="8" v-for="(feat, i) in features" :key="feat.title">
          <div class="feature-card" :class="`feature-card-${i + 1}`">
            <div class="feature-icon-box">
              <span class="feature-icon">{{ feat.icon }}</span>
            </div>
            <h3>{{ feat.title }}</h3>
            <p>{{ feat.desc }}</p>
          </div>
        </el-col>
      </el-row>
    </section>
  </div>
</template>

<script setup lang="ts">
const features = [
  { icon: '🔍', title: '智能法律检索', desc: '基于AI语义理解，精准匹配法规、案例和裁判文书，秒级检索百万级法律数据库' },
  { icon: '📝', title: 'AI文书生成', desc: '选择场景一键生成起诉状、答辩状、合同等法律文书，专业规范高效' },
  { icon: '💬', title: '在线法律咨询', desc: 'AI助手+真人律师双通道，图文电话灵活沟通，快速获取专业法律意见' },
]
</script>

<style lang="scss" scoped>
.home-page {
  max-width: 1200px;
  margin: 0 auto;
}

// ═══════════════ Hero ═══════════════
.hero {
  text-align: center;
  padding: 60px 0 50px;
  position: relative;
  overflow: hidden;
}

.hero-glow {
  position: absolute;
  border-radius: 50%;
  pointer-events: none;
  filter: blur(80px);
  opacity: 0.4;
}
.hero-glow-1 {
  width: 300px; height: 300px;
  background: rgba(184,150,62,0.15);
  top: -60px; right: 10%;
}
.hero-glow-2 {
  width: 250px; height: 250px;
  background: rgba(76,110,245,0.12);
  bottom: 0; left: 5%;
}

.hero-badge {
  display: inline-block;
  padding: 6px 18px;
  border-radius: 20px;
  background: rgba(184,150,62,0.08);
  border: 1px solid rgba(184,150,62,0.2);
  font-size: 13px;
  color: #8a6d2e;
  font-weight: 500;
  margin-bottom: 24px;
}

.hero-title {
  font-size: 48px;
  font-weight: 700;
  color: #1e1e2e;
  line-height: 1.3;
  margin: 0 0 20px;
  letter-spacing: 1px;
}

.hero-highlight {
  background: linear-gradient(135deg, #b8963e, #8a6d2e);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
  background-clip: text;
}

.hero-subtitle {
  font-size: 15px;
  color: #5c5c7a;
  line-height: 1.8;
  margin: 0 0 36px;
}

.hero-actions {
  display: flex;
  gap: 14px;
  justify-content: center;
  margin-bottom: 56px;

  .hero-btn-outline {
    border: 2px solid #d0d4e0 !important;
    color: #5c5c7a !important;
    background: transparent !important;
    &:hover { border-color: #b8963e !important; color: #b8963e !important; }
  }
}

.hero-stats {
  display: flex;
  justify-content: center;
  align-items: center;
  gap: 48px;

  .stat-item {
    display: flex;
    flex-direction: column;
    align-items: center;
    .stat-number {
      font-size: 36px; font-weight: 700; color: #1e1e2e;
      .stat-plus { color: #b8963e; }
    }
    .stat-label { font-size: 13px; color: #5c5c7a; margin-top: 4px; }
  }
  .stat-divider {
    width: 1px; height: 40px; background: #e2e4eb;
  }
}

// ═══════════════ Features ═══════════════
.features {
  padding: 60px 0 80px;
}

.section-header {
  text-align: center;
  margin-bottom: 48px;
  .section-title { font-size: 30px; font-weight: 700; color: #1e1e2e; margin: 0 0 8px; }
  .section-sub { font-size: 14px; color: #5c5c7a; margin: 0; }
}

.feature-card {
  text-align: center;
  padding: 36px 24px;
  border-radius: 16px;
  background: #fff;
  border: 1px solid #e8eaf0;
  transition: all 0.3s ease;
  position: relative;
  overflow: hidden;

  &::before {
    content: '';
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 3px;
  }

  &:hover {
    transform: translateY(-4px);
    box-shadow: 0 16px 40px rgba(0,0,0,0.08);
  }
}

.feature-card-1::before { background: linear-gradient(90deg, #b8963e, #d4b96a); }
.feature-card-2::before { background: linear-gradient(90deg, #4c6ef5, #7950f2); }
.feature-card-3::before { background: linear-gradient(90deg, #2f9e44, #40c057); }

.feature-icon-box {
  width: 64px; height: 64px;
  margin: 0 auto 20px;
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  .feature-icon { font-size: 30px; }
}

.feature-card-1 .feature-icon-box { background: rgba(184,150,62,0.08); }
.feature-card-2 .feature-icon-box { background: rgba(76,110,245,0.08); }
.feature-card-3 .feature-icon-box { background: rgba(47,158,68,0.08); }

.feature-card h3 {
  font-size: 17px; font-weight: 700; color: #1e1e2e; margin: 0 0 10px;
}

.feature-card p {
  font-size: 13px; color: #5c5c7a; line-height: 1.7; margin: 0;
}
</style>
