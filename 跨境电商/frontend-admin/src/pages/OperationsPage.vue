<script setup>
import { ref, computed } from "vue";
import SectionBlock from "../components/SectionBlock.vue";
import SvgIcon from "../components/SvgIcon.vue";

const activeTab = ref("trend");
const tabs = [
  { key: "trend", label: "选品趋势", icon: "trendUp" },
  { key: "listing", label: "Listing 工坊", icon: "edit" },
  { key: "ads", label: "广告诊断", icon: "activity" },
  { key: "campaign", label: "活动排期", icon: "calendar" }
];

// ── 选品趋势 ──
const trendCategories = [
  { name: "玻尿酸保湿", heat: 95, trend: "+18%", country: "美国站", status: "爆发期", color: "#c45757" },
  { name: "维C美白", heat: 88, trend: "+12%", country: "日本站", status: "上升期", color: "#d9a86c" },
  { name: "视黄醇抗衰", heat: 82, trend: "+25%", country: "欧洲站", status: "爆发期", color: "#c45757" },
  { name: "烟酰胺控油", heat: 76, trend: "+8%", country: "美国站", status: "稳定期", color: "#2563eb" },
  { name: "积雪草修护", heat: 71, trend: "+15%", country: "东南亚站", status: "上升期", color: "#d9a86c" },
  { name: "水杨酸祛痘", heat: 68, trend: "+5%", country: "美国站", status: "稳定期", color: "#2563eb" },
  { name: "神经酰胺屏障", heat: 63, trend: "+32%", country: "韩国站", status: "爆发期", color: "#c45757" },
  { name: "防晒SPF50+", heat: 91, trend: "+22%", country: "全站", status: "爆发期", color: "#c45757" }
];

const competitors = [
  { brand: "CeraVe", category: "保湿", marketShare: "18.5%", change: "+2.3%", price: "$12-25", rating: 4.6 },
  { brand: "The Ordinary", category: "精华", marketShare: "15.2%", change: "+4.1%", price: "$6-15", rating: 4.5 },
  { brand: "La Roche-Posay", category: "防晒", marketShare: "12.8%", change: "+1.5%", price: "$20-38", rating: 4.7 },
  { brand: "Paula's Choice", category: "祛痘", marketShare: "9.3%", change: "-0.8%", price: "$15-30", rating: 4.4 },
  { brand: "COSRX", category: "修护", marketShare: "8.7%", change: "+3.2%", price: "$10-22", rating: 4.5 }
];

// ── Listing 工坊 ──
const listingForm = ref({
  productName: "玻尿酸保湿精华液 30ml",
  category: "护肤精华",
  keywords: "hyaluronic acid, serum, moisturizing, anti-aging, skincare",
  targetMarket: "美国站"
});
const listingGenerated = ref(false);
const listingResult = ref({
  title: "Hyaluronic Acid Serum 30ml - Deep Hydrating & Anti-Aging Face Essence | Vitamin B5 + Niacinamide | For All Skin Types",
  bullets: [
    "💧 DEEP HYDRATION: Premium 2% hyaluronic acid formula penetrates 10 layers deep, locking moisture for 72 hours",
    "✨ ANTI-AGING POWER: Combined with Vitamin B5 and Niacinamide to reduce fine lines and improve skin elasticity",
    "🌿 CLEAN BEAUTY: Fragrance-free, paraben-free, cruelty-free. Dermatologist tested and approved",
    "🎯 ALL SKIN TYPES: Lightweight, non-greasy formula perfect for dry, oily, combination and sensitive skin",
    "📦 VALUE SIZE: 30ml concentrated formula lasts 60+ days with daily use. Best value per ml in the market"
  ],
  description: "Transform your skincare routine with our professional-grade Hyaluronic Acid Serum. This advanced formula combines multiple molecular weights of hyaluronic acid with Vitamin B5 and Niacinamide to deliver unprecedented hydration depth. Clinically proven to improve skin moisture by 127% in just 4 weeks.",
  searchTerms: ["hyaluronic acid serum", "face moisturizer", "anti aging", "vitamin b5 serum", "niacinamide", "korean skincare", "glass skin", "plumping serum"]
});

const keywordPacks = [
  { name: "保湿核心词包", count: 45, topWords: "hyaluronic acid, moisturizer, hydration, serum", performance: 92 },
  { name: "抗衰功效词包", count: 38, topWords: "anti-aging, wrinkle, firming, collagen", performance: 87 },
  { name: "成分热词包", count: 52, topWords: "niacinamide, retinol, vitamin C, peptides", performance: 85 },
  { name: "肤质场景词包", count: 33, topWords: "dry skin, oily skin, sensitive, acne-prone", performance: 78 }
];

function generateListing() {
  listingGenerated.value = true;
}

// ── 广告诊断 ──
const adCampaigns = [
  { name: "玻尿酸精华-品牌推广", type: "SP", spend: 12580, sales: 45600, impressions: 385000, clicks: 12800, ctr: "3.32%", cvr: "8.5%", acos: "27.6%", status: "运行中", health: "优秀" },
  { name: "防晒乳-夏季攻势", type: "SB", spend: 8920, sales: 28900, impressions: 520000, clicks: 9800, ctr: "1.88%", cvr: "6.2%", acos: "30.9%", status: "运行中", health: "良好" },
  { name: "面膜套装-关键词拓展", type: "SP", spend: 5680, sales: 12300, impressions: 210000, clicks: 5200, ctr: "2.48%", cvr: "4.8%", acos: "46.2%", status: "运行中", health: "警告" },
  { name: "身体乳-竞品定向", type: "SD", spend: 3200, sales: 4800, impressions: 98000, clicks: 2100, ctr: "2.14%", cvr: "3.2%", acos: "66.7%", status: "运行中", health: "危险" },
  { name: "眼霜-长尾词精准", type: "SP", spend: 2150, sales: 8900, impressions: 65000, clicks: 3800, ctr: "5.85%", cvr: "12.1%", acos: "24.2%", status: "运行中", health: "优秀" }
];

const adSuggestions = [
  { type: "降低出价", campaign: "面膜套装-关键词拓展", keyword: "face mask set", reason: "ACOS 超过 45%，近7天无转化", impact: "预计节省 ¥850/周", priority: "高" },
  { type: "否定关键词", campaign: "身体乳-竞品定向", keyword: "free body lotion", reason: "无效流量占比 23%", impact: "预计减少 ¥320/周浪费", priority: "高" },
  { type: "提高预算", campaign: "眼霜-长尾词精准", keyword: "eye cream anti wrinkle", reason: "ACOS 仅 24%，预算频繁耗尽", impact: "预计增加 ¥2400/周销售", priority: "中" },
  { type: "新增广告组", campaign: "玻尿酸精华-品牌推广", keyword: "best serum 2026", reason: "品类搜索量上升 35%", impact: "预计获取 ¥5000+新销售", priority: "中" }
];

function getHealthColor(h) {
  return { "优秀": "#16a34a", "良好": "#2563eb", "警告": "#d9a86c", "危险": "#c45757" }[h] || "#666";
}

// ── 活动排期 ──
const campaigns = [
  { name: "Prime Day 大促", type: "平台大促", date: "2026-07-12 ~ 07-13", status: "准备中", products: 28, budget: "¥50,000", expectedROI: "350%", progress: 75 },
  { name: "夏季防晒专题", type: "季节促销", date: "2026-07-01 ~ 08-31", status: "进行中", products: 15, budget: "¥20,000", expectedROI: "280%", progress: 45 },
  { name: "新品上市-神经酰胺系列", type: "上新推广", date: "2026-07-15 ~ 07-30", status: "准备中", products: 6, budget: "¥15,000", expectedROI: "200%", progress: 30 },
  { name: "会员日-VIP专享", type: "会员活动", date: "2026-07-20", status: "计划中", products: 20, budget: "¥8,000", expectedROI: "180%", progress: 10 },
  { name: "清仓特卖-临期品", type: "清仓处理", date: "2026-07-08 ~ 07-15", status: "进行中", products: 12, budget: "¥5,000", expectedROI: "120%", progress: 60 },
  { name: "Black Friday 预热", type: "平台大促", date: "2026-11-20 ~ 11-30", status: "计划中", products: 45, budget: "¥80,000", expectedROI: "400%", progress: 5 }
];

function getCampaignStatusColor(s) {
  return { "进行中": "#16a34a", "准备中": "#d9a86c", "计划中": "#999" }[s] || "#666";
}

function getPriorityColor(p) {
  return p === "高" ? "#c45757" : p === "中" ? "#d9a86c" : "#2563eb";
}
</script>

<template>
  <div class="ops-page">
    <!-- Tab 切换 -->
    <div class="ops-tabs">
      <button
        v-for="t in tabs" :key="t.key"
        :class="['ops-tab', { active: activeTab === t.key }]"
        @click="activeTab = t.key"
      >
        <SvgIcon :name="t.icon" size="16" />
        <span>{{ t.label }}</span>
      </button>
    </div>

    <!-- ====== 选品趋势 ====== -->
    <template v-if="activeTab === 'trend'">
      <SectionBlock title="🔥 热销成分 & 功效趋势" subtitle="按成分、功效、肤质和国家站点分析热卖趋势">
        <div class="trend-grid">
          <div class="trend-header">
            <span class="th-trend">成分/功效</span>
            <span class="th-heat">热度指数</span>
            <span class="th-bar">趋势图</span>
            <span class="th-change">环比变化</span>
            <span class="th-country">热门站点</span>
            <span class="th-status">生命周期</span>
          </div>
          <div v-for="item in trendCategories" :key="item.name" class="trend-row">
            <span class="td-trend"><strong>{{ item.name }}</strong></span>
            <span class="td-heat"><strong :style="{ color: item.color }">{{ item.heat }}</strong></span>
            <span class="td-bar">
              <div class="heat-bar"><div class="heat-fill" :style="{ width: item.heat + '%', background: item.color }"></div></div>
            </span>
            <span class="td-change" :style="{ color: '#16a34a' }">{{ item.trend }}</span>
            <span class="td-country">{{ item.country }}</span>
            <span class="td-status">
              <span class="phase-tag" :style="{ background: item.color + '20', color: item.color }">{{ item.status }}</span>
            </span>
          </div>
        </div>
      </SectionBlock>

      <SectionBlock title="🏢 竞品对比分析" subtitle="跟踪主要竞品品牌的市场份额与定价策略">
        <div class="competitor-table">
          <div class="comp-header">
            <span class="comp-c">品牌</span>
            <span class="comp-c">主营品类</span>
            <span class="comp-c">市场份额</span>
            <span class="comp-c">变化</span>
            <span class="comp-c">价格区间</span>
            <span class="comp-c">评分</span>
          </div>
          <div v-for="c in competitors" :key="c.brand" class="comp-row">
            <span class="comp-c"><strong>{{ c.brand }}</strong></span>
            <span class="comp-c">{{ c.category }}</span>
            <span class="comp-c">{{ c.marketShare }}</span>
            <span class="comp-c" :style="{ color: c.change.startsWith('+') ? '#16a34a' : '#c45757' }">{{ c.change }}</span>
            <span class="comp-c">{{ c.price }}</span>
            <span class="comp-c">⭐ {{ c.rating }}</span>
          </div>
        </div>
      </SectionBlock>
    </template>

    <!-- ====== Listing 工坊 ====== -->
    <template v-if="activeTab === 'listing'">
      <SectionBlock title="✍️ AI Listing 生成器" subtitle="输入商品信息，自动生成标题、五点描述、A+文案">
        <div class="listing-workspace">
          <div class="listing-form">
            <div class="form-row">
              <label>商品名称</label>
              <input v-model="listingForm.productName" placeholder="输入商品名称" />
            </div>
            <div class="form-row">
              <label>商品品类</label>
              <input v-model="listingForm.category" placeholder="如：护肤精华" />
            </div>
            <div class="form-row">
              <label>核心关键词</label>
              <input v-model="listingForm.keywords" placeholder="逗号分隔多个关键词" />
            </div>
            <div class="form-row">
              <label>目标站点</label>
              <select v-model="listingForm.targetMarket">
                <option>美国站</option><option>欧洲站</option><option>日本站</option><option>东南亚站</option>
              </select>
            </div>
            <button class="btn-generate" @click="generateListing">🤖 AI 一键生成</button>
          </div>

          <div v-if="listingGenerated" class="listing-result">
            <div class="result-section">
              <h4>📌 标题 (Title)</h4>
              <div class="result-box">{{ listingResult.title }}</div>
            </div>
            <div class="result-section">
              <h4>📝 五点描述 (Bullet Points)</h4>
              <div class="result-box">
                <div v-for="(b, i) in listingResult.bullets" :key="i" class="bullet-item">{{ b }}</div>
              </div>
            </div>
            <div class="result-section">
              <h4>📄 商品描述 (Description)</h4>
              <div class="result-box">{{ listingResult.description }}</div>
            </div>
            <div class="result-section">
              <h4>🔑 搜索关键词 (Search Terms)</h4>
              <div class="keyword-tags">
                <span v-for="kw in listingResult.searchTerms" :key="kw" class="kw-tag">{{ kw }}</span>
              </div>
            </div>
          </div>
        </div>
      </SectionBlock>

      <SectionBlock title="📦 关键词包管理" subtitle="管理和优化广告关键词组合">
        <div class="kw-pack-grid">
          <div v-for="pack in keywordPacks" :key="pack.name" class="kw-pack-card">
            <div class="pack-header">
              <strong>{{ pack.name }}</strong>
              <span class="pack-count">{{ pack.count }} 词</span>
            </div>
            <div class="pack-words">{{ pack.topWords }}</div>
            <div class="pack-footer">
              <div class="pack-bar"><div class="pack-fill" :style="{ width: pack.performance + '%' }"></div></div>
              <span class="pack-score">{{ pack.performance }}分</span>
            </div>
          </div>
        </div>
      </SectionBlock>
    </template>

    <!-- ====== 广告诊断 ====== -->
    <template v-if="activeTab === 'ads'">
      <!-- 汇总指标 -->
      <div class="ad-summary">
        <div class="ad-metric">
          <div class="metric-label">总花费</div>
          <div class="metric-value">¥32,530</div>
          <div class="metric-sub">本月累计</div>
        </div>
        <div class="ad-metric">
          <div class="metric-label">总销售额</div>
          <div class="metric-value" style="color:#16a34a">¥100,500</div>
          <div class="metric-sub">本月累计</div>
        </div>
        <div class="ad-metric">
          <div class="metric-label">平均 ACOS</div>
          <div class="metric-value" style="color:#d9a86c">32.4%</div>
          <div class="metric-sub">目标 < 30%</div>
        </div>
        <div class="ad-metric">
          <div class="metric-label">平均 ROI</div>
          <div class="metric-value" style="color:#2563eb">3.09</div>
          <div class="metric-sub">投入产出比</div>
        </div>
      </div>

      <SectionBlock title="📊 广告活动明细" subtitle="各广告组的 CTR、CVR、ACOS 和 ROI 数据">
        <div class="ad-table">
          <div class="ad-thead">
            <span class="ad-c ad-name">广告活动</span>
            <span class="ad-c">类型</span>
            <span class="ad-c">花费</span>
            <span class="ad-c">销售额</span>
            <span class="ad-c">CTR</span>
            <span class="ad-c">CVR</span>
            <span class="ad-c">ACOS</span>
            <span class="ad-c">健康度</span>
          </div>
          <div v-for="ad in adCampaigns" :key="ad.name" class="ad-trow">
            <span class="ad-c ad-name"><strong>{{ ad.name }}</strong></span>
            <span class="ad-c"><span class="type-badge">{{ ad.type }}</span></span>
            <span class="ad-c">¥{{ ad.spend.toLocaleString() }}</span>
            <span class="ad-c">¥{{ ad.sales.toLocaleString() }}</span>
            <span class="ad-c">{{ ad.ctr }}</span>
            <span class="ad-c">{{ ad.cvr }}</span>
            <span class="ad-c">{{ ad.acos }}</span>
            <span class="ad-c">
              <span class="health-dot" :style="{ background: getHealthColor(ad.health) }"></span>
              {{ ad.health }}
            </span>
          </div>
        </div>
      </SectionBlock>

      <SectionBlock title="💡 AI 优化建议" subtitle="基于数据分析自动生成的广告优化建议">
        <div class="suggest-list">
          <div v-for="(s, i) in adSuggestions" :key="i" class="suggest-card">
            <div class="suggest-left">
              <span class="suggest-type" :style="{ background: getPriorityColor(s.priority) + '20', color: getPriorityColor(s.priority) }">{{ s.type }}</span>
              <div class="suggest-info">
                <strong>{{ s.campaign }}</strong>
                <span class="suggest-kw">关键词: {{ s.keyword }}</span>
              </div>
            </div>
            <div class="suggest-right">
              <span class="suggest-reason">{{ s.reason }}</span>
              <span class="suggest-impact">{{ s.impact }}</span>
              <span class="suggest-priority" :style="{ color: getPriorityColor(s.priority) }">{{ s.priority }}优先级</span>
            </div>
          </div>
        </div>
      </SectionBlock>
    </template>

    <!-- ====== 活动排期 ====== -->
    <template v-if="activeTab === 'campaign'">
      <SectionBlock title="📅 促销活动日历" subtitle="统一管理上新、促销、清仓和平台大促">
        <div class="campaign-list">
          <div v-for="c in campaigns" :key="c.name" class="campaign-card">
            <div class="campaign-top">
              <div class="campaign-info">
                <strong>{{ c.name }}</strong>
                <span class="campaign-type" >{{ c.type }}</span>
              </div>
              <span class="campaign-status" :style="{ color: getCampaignStatusColor(c.status) }">{{ c.status }}</span>
            </div>
            <div class="campaign-meta">
              <span>📅 {{ c.date }}</span>
              <span>📦 {{ c.products }} 件商品</span>
              <span>💰 预算 {{ c.budget }}</span>
              <span>📈 预期 ROI {{ c.expectedROI }}</span>
            </div>
            <div class="campaign-progress">
              <div class="progress-bar">
                <div class="progress-fill" :style="{ width: c.progress + '%' }"></div>
              </div>
              <span class="progress-text">准备进度 {{ c.progress }}%</span>
            </div>
          </div>
        </div>
      </SectionBlock>
    </template>
  </div>
</template>

<style scoped>
.ops-page { display: flex; flex-direction: column; gap: 20px; }

/* Tab 栏 */
.ops-tabs { display: flex; gap: 4px; background: #fff; border-radius: 8px; padding: 4px; border: 1px solid #e8e8e8; }
.ops-tab { display: flex; align-items: center; gap: 6px; padding: 10px 18px; border: none; background: none; border-radius: 6px; cursor: pointer; font-size: 14px; color: #666; transition: all .2s; }
.ops-tab:hover { background: #f5f5f5; }
.ops-tab.active { background: #c45757; color: #fff; }

/* 趋势表格 */
.trend-grid { border: 1px solid #e8e8e8; border-radius: 8px; overflow: hidden; }
.trend-header, .trend-row { display: grid; grid-template-columns: 1.4fr .8fr 1.2fr .8fr .9fr .9fr; padding: 10px 16px; align-items: center; }
.trend-header { background: #f8f8f8; font-size: 12px; color: #999; font-weight: 500; }
.trend-row { border-top: 1px solid #f0f0f0; font-size: 13px; transition: background .15s; }
.trend-row:hover { background: #fafafa; }
.heat-bar { height: 6px; background: #f0f0f0; border-radius: 3px; }
.heat-fill { height: 100%; border-radius: 3px; transition: width .5s; }
.phase-tag { padding: 2px 8px; border-radius: 4px; font-size: 12px; white-space: nowrap; }

/* 竞品 */
.competitor-table { border: 1px solid #e8e8e8; border-radius: 8px; overflow: hidden; }
.comp-header, .comp-row { display: grid; grid-template-columns: 1.2fr .8fr .8fr .8fr .8fr .8fr; padding: 10px 16px; align-items: center; }
.comp-header { background: #f8f8f8; font-size: 12px; color: #999; }
.comp-row { border-top: 1px solid #f0f0f0; font-size: 13px; }
.comp-row:hover { background: #fafafa; }

/* Listing 工坊 */
.listing-workspace { display: flex; flex-direction: column; gap: 20px; }
.listing-form { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; padding: 16px; background: #fafafa; border-radius: 8px; }
.form-row { display: flex; flex-direction: column; gap: 4px; }
.form-row label { font-size: 12px; color: #666; font-weight: 500; }
.form-row input, .form-row select { padding: 8px 12px; border: 1px solid #ddd; border-radius: 6px; font-size: 13px; }
.btn-generate { grid-column: 1/-1; padding: 10px; border: none; background: #c45757; color: #fff; border-radius: 6px; cursor: pointer; font-size: 14px; font-weight: 500; }
.btn-generate:hover { background: #b04545; }
.listing-result { display: flex; flex-direction: column; gap: 16px; }
.result-section h4 { margin-bottom: 8px; font-size: 14px; }
.result-box { background: #fafafa; border: 1px solid #e8e8e8; border-radius: 8px; padding: 12px 16px; font-size: 13px; line-height: 1.7; }
.bullet-item { padding: 4px 0; border-bottom: 1px dashed #eee; }
.bullet-item:last-child { border-bottom: none; }
.keyword-tags { display: flex; flex-wrap: wrap; gap: 6px; }
.kw-tag { padding: 4px 10px; background: #e8f0fe; color: #2563eb; border-radius: 4px; font-size: 12px; }

/* 关键词包 */
.kw-pack-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: 12px; }
.kw-pack-card { border: 1px solid #e8e8e8; border-radius: 8px; padding: 14px; background: #fff; }
.pack-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
.pack-count { font-size: 12px; color: #999; }
.pack-words { font-size: 12px; color: #666; margin-bottom: 10px; line-height: 1.5; }
.pack-footer { display: flex; align-items: center; gap: 8px; }
.pack-bar { flex: 1; height: 5px; background: #f0f0f0; border-radius: 3px; }
.pack-fill { height: 100%; background: #2563eb; border-radius: 3px; }
.pack-score { font-size: 12px; color: #2563eb; font-weight: 500; }

/* 广告汇总 */
.ad-summary { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
.ad-metric { background: #fff; border: 1px solid #e8e8e8; border-radius: 8px; padding: 16px; text-align: center; }
.metric-label { font-size: 12px; color: #999; margin-bottom: 4px; }
.metric-value { font-size: 24px; font-weight: 700; }
.metric-sub { font-size: 11px; color: #bbb; margin-top: 2px; }

/* 广告表格 */
.ad-table { border: 1px solid #e8e8e8; border-radius: 8px; overflow: hidden; }
.ad-thead, .ad-trow { display: grid; grid-template-columns: 2fr .6fr .8fr .8fr .6fr .6fr .7fr .8fr; padding: 10px 16px; align-items: center; }
.ad-thead { background: #f8f8f8; font-size: 12px; color: #999; }
.ad-trow { border-top: 1px solid #f0f0f0; font-size: 13px; }
.ad-trow:hover { background: #fafafa; }
.ad-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.type-badge { padding: 2px 6px; background: #e8f0fe; color: #2563eb; border-radius: 3px; font-size: 11px; font-weight: 500; }
.health-dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 4px; vertical-align: middle; }

/* 优化建议 */
.suggest-list { display: flex; flex-direction: column; gap: 10px; }
.suggest-card { display: flex; justify-content: space-between; align-items: center; padding: 14px 16px; border: 1px solid #e8e8e8; border-radius: 8px; }
.suggest-left { display: flex; align-items: center; gap: 12px; }
.suggest-type { padding: 4px 10px; border-radius: 4px; font-size: 12px; font-weight: 500; white-space: nowrap; }
.suggest-info { display: flex; flex-direction: column; gap: 2px; }
.suggest-kw { font-size: 12px; color: #999; }
.suggest-right { display: flex; align-items: center; gap: 16px; font-size: 12px; }
.suggest-reason { color: #666; max-width: 200px; }
.suggest-impact { color: #16a34a; font-weight: 500; }
.suggest-priority { font-weight: 600; }

/* 活动排期 */
.campaign-list { display: flex; flex-direction: column; gap: 12px; }
.campaign-card { border: 1px solid #e8e8e8; border-radius: 8px; padding: 16px; background: #fff; }
.campaign-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
.campaign-info { display: flex; align-items: center; gap: 10px; }
.campaign-type { padding: 2px 8px; background: #f0f0f0; border-radius: 4px; font-size: 12px; color: #666; }
.campaign-status { font-weight: 600; font-size: 13px; }
.campaign-meta { display: flex; flex-wrap: wrap; gap: 16px; font-size: 13px; color: #666; margin-bottom: 12px; }
.campaign-progress { display: flex; align-items: center; gap: 12px; }
.progress-bar { flex: 1; height: 6px; background: #f0f0f0; border-radius: 3px; }
.progress-fill { height: 100%; background: linear-gradient(90deg, #c45757, #d9a86c); border-radius: 3px; transition: width .5s; }
.progress-text { font-size: 12px; color: #999; white-space: nowrap; }
</style>
