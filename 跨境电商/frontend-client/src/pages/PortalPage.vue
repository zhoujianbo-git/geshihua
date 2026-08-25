<script setup>
import { ref, computed, onMounted, onUnmounted } from "vue";
import SvgIcon from "../components/SvgIcon.vue";

const emit = defineEmits(["require-login"]);

const searchKeyword = ref("");
const activeCategory = ref("");
const hoveredCategory = ref("");

const categories = [
  { name: "护肤品", icon: "heart", subs: ["爽肤水", "面霜", "乳液", "眼霜", "防晒"] },
  { name: "精华液", icon: "zap", subs: ["美白精华", "抗老精华", "保湿精华", "修护精华"] },
  { name: "面膜", icon: "star", subs: ["贴片面膜", "涂抹面膜", "睡眠面膜", "清洁面膜"] },
  { name: "彩妆", icon: "star", subs: ["口红", "眼影", "粉底", "腮红", "眉笔"] },
  { name: "身体护理", icon: "heart", subs: ["身体乳", "护手霜", "沐浴露", "磨砂膏"] },
  { name: "洁面", icon: "refresh", subs: ["洁面乳", "洁面泡沫", "卸妆水", "卸妆油"] },
  { name: "香氛", icon: "heart", subs: ["女士香水", "男士香水", "香薰", "身体喷雾"] },
  { name: "套装", icon: "package", subs: ["护肤套装", "彩妆套装", "礼盒套装", "旅行套装"] }
];

const products = ref([
  { id: 1, name: "积雪草舒缓爽肤水 150ml", category: "护肤品", price: 89, original_price: 119, rating: 4.8, sales: 2340, image: "skincare", tags: ["热销", "敏感肌"] },
  { id: 2, name: "玻尿酸精华液 30ml", category: "精华液", price: 128, original_price: 168, rating: 4.9, sales: 1856, image: "serum", tags: ["新品"] },
  { id: 3, name: "维C亮白面膜 5片装", category: "面膜", price: 59, original_price: 79, rating: 4.7, sales: 5621, image: "mask", tags: ["热销", "爆款"] },
  { id: 4, name: "视黄醇抗皱面霜 50ml", category: "护肤品", price: 198, original_price: 258, rating: 4.6, sales: 890, image: "skincare", tags: ["抗老"] },
  { id: 5, name: "哑光口红 #01 正红色", category: "彩妆", price: 79, original_price: 99, rating: 4.8, sales: 3200, image: "lipstick", tags: ["热销"] },
  { id: 6, name: "12色大地眼影盘", category: "彩妆", price: 149, original_price: 189, rating: 4.5, sales: 1230, image: "palette", tags: [] },
  { id: 7, name: "SPF50防晒霜 60ml", category: "护肤品", price: 109, original_price: 139, rating: 4.9, sales: 4560, image: "skincare", tags: ["夏季必备"] },
  { id: 8, name: "乳木果身体乳 250ml", category: "身体护理", price: 69, original_price: 89, rating: 4.7, sales: 1890, image: "bodycare", tags: [] },
  { id: 9, name: "玫瑰护手霜 75ml", category: "身体护理", price: 39, original_price: 49, rating: 4.6, sales: 3450, image: "bodycare", tags: ["好评如潮"] },
  { id: 10, name: "烟酰胺美白精华 30ml", category: "精华液", price: 158, original_price: 198, rating: 4.8, sales: 2100, image: "serum", tags: ["美白"] },
  { id: 11, name: "花香调香水 50ml", category: "香氛", price: 268, original_price: 328, rating: 4.5, sales: 780, image: "fragrance", tags: [] },
  { id: 12, name: "A款礼盒套装", category: "套装", price: 399, original_price: 499, rating: 4.9, sales: 456, image: "gift", tags: ["送礼首选"] }
]);

const filteredProducts = computed(() => {
  return products.value.filter(p => {
    if (activeCategory.value && p.category !== activeCategory.value) return false;
    if (searchKeyword.value) {
      const kw = searchKeyword.value.toLowerCase();
      if (!p.name.toLowerCase().includes(kw) && !p.category.includes(kw)) return false;
    }
    return true;
  });
});

function handleSearch() {
  if (searchKeyword.value) emit("require-login");
}
function handleBuy() {
  emit("require-login");
}
function handleLogin() {
  emit("require-login");
}

const productIcons = {
  skincare: '<circle cx="12" cy="12" r="10" fill="#e0f2fe" stroke="#3b82f6" stroke-width="0.5"/><path d="M12 6v12M8 10h8" stroke="#3b82f6" stroke-width="1.5" fill="none" stroke-linecap="round"/>',
  serum: '<circle cx="12" cy="12" r="10" fill="#f0fdf4" stroke="#22c55e" stroke-width="0.5"/><path d="M12 7v10M9 12l3 3 3-3" stroke="#22c55e" stroke-width="1.5" fill="none" stroke-linecap="round"/>',
  mask: '<circle cx="12" cy="12" r="10" fill="#fef3c7" stroke="#f59e0b" stroke-width="0.5"/><circle cx="9" cy="10" r="1.5" fill="#f59e0b"/><circle cx="15" cy="10" r="1.5" fill="#f59e0b"/><path d="M9 15c1 1.5 5 1.5 6 0" stroke="#f59e0b" stroke-width="1.5" fill="none" stroke-linecap="round"/>',
  lipstick: '<circle cx="12" cy="12" r="10" fill="#fce7f3" stroke="#ec4899" stroke-width="0.5"/><rect x="10" y="6" width="4" height="8" rx="2" fill="#ec4899"/><rect x="10" y="14" width="4" height="4" rx="1" fill="#ec4899" opacity="0.5"/>',
  palette: '<circle cx="12" cy="12" r="10" fill="#faf5ff" stroke="#a855f7" stroke-width="0.5"/><circle cx="9" cy="9" r="2" fill="#a855f7" opacity="0.7"/><circle cx="15" cy="9" r="2" fill="#ec4899" opacity="0.7"/><circle cx="9" cy="15" r="2" fill="#f59e0b" opacity="0.7"/><circle cx="15" cy="15" r="2" fill="#22c55e" opacity="0.7"/>',
  bodycare: '<circle cx="12" cy="12" r="10" fill="#f0fdfa" stroke="#14b8a6" stroke-width="0.5"/><ellipse cx="12" cy="13" rx="5" ry="6" fill="none" stroke="#14b8a6" stroke-width="1.5"/><path d="M12 7v2" stroke="#14b8a6" stroke-width="1.5" stroke-linecap="round"/>',
  fragrance: '<circle cx="12" cy="12" r="10" fill="#fdf2f8" stroke="#d946ef" stroke-width="0.5"/><rect x="9" y="10" width="6" height="8" rx="2" fill="none" stroke="#d946ef" stroke-width="1.5"/><path d="M10 10V8a2 2 0 014 0v2" stroke="#d946ef" stroke-width="1.5" fill="none"/>',
  gift: '<circle cx="12" cy="12" r="10" fill="#fef2f2" stroke="#ef4444" stroke-width="0.5"/><rect x="7" y="10" width="10" height="8" rx="1" fill="none" stroke="#ef4444" stroke-width="1.5"/><path d="M12 10v8M7 14h10" stroke="#ef4444" stroke-width="1" stroke-linecap="round"/>'
};

const banners = [
  { title: "品质美妆 自营保障", sub: "正品直采 · 品质保障 · 极速发货", color: "linear-gradient(135deg, #14786c, #17a698)" },
  { title: "夏日防晒季", sub: "SPF50+ 全波段防护 限时特惠", color: "linear-gradient(135deg, #d9a86c, #e8c89e)" },
  { title: "新人专享礼", sub: "注册即送 满200减50 优惠券", color: "linear-gradient(135deg, #6366f1, #818cf8)" }
];
const currentBanner = ref(0);

// 商品推荐数据
const recommendSections = [
  {
    key: "hot",
    title: "热销爆款",
    subtitle: "万人回购 口碑之选",
    color: "#c45757",
    items: [
      { id: 101, name: "维C亮白面膜 5片装", price: 59, original_price: 79, tag: "爆款", rating: 4.7, sales: 5621, image: "mask" },
      { id: 102, name: "SPF50防晒霜 60ml", price: 109, original_price: 139, tag: "夏季必备", rating: 4.9, sales: 4560, image: "skincare" },
      { id: 103, name: "玫瑰护手霜 75ml", price: 39, original_price: 49, tag: "好评如潮", rating: 4.6, sales: 3450, image: "bodycare" },
      { id: 104, name: "哑光口红 #01 正红色", price: 79, original_price: 99, tag: "热销", rating: 4.8, sales: 3200, image: "lipstick" },
      { id: 105, name: "积雪草舒缓爽肤水 150ml", price: 89, original_price: 119, tag: "敏感肌", rating: 4.8, sales: 2340, image: "skincare" },
      { id: 106, name: "烟酰胺美白精华 30ml", price: 158, original_price: 198, tag: "美白", rating: 4.8, sales: 2100, image: "serum" }
    ]
  },
  {
    key: "new",
    title: "新品上市",
    subtitle: "尝鲜体验 先人一步",
    color: "#2563eb",
    items: [
      { id: 201, name: "玻尿酸精华液 30ml", price: 128, original_price: 168, tag: "新品", rating: 4.9, sales: 1856, image: "serum" },
      { id: 202, name: "视黄醇抗皱面霜 50ml", price: 198, original_price: 258, tag: "抗老", rating: 4.6, sales: 890, image: "skincare" },
      { id: 203, name: "A款礼盒套装", price: 399, original_price: 499, tag: "送礼首选", rating: 4.9, sales: 456, image: "gift" },
      { id: 204, name: "花香调香水 50ml", price: 268, original_price: 328, tag: "新品", rating: 4.5, sales: 780, image: "fragrance" },
      { id: 205, name: "12色大地眼影盘", price: 149, original_price: 189, tag: "新品", rating: 4.5, sales: 1230, image: "palette" }
    ]
  },
  {
    key: "sale",
    title: "限时特惠",
    subtitle: "超值折扣 手慢无",
    color: "#d9a86c",
    items: [
      { id: 301, name: "乳木果身体乳 250ml", price: 69, original_price: 89, tag: "限时折扣", rating: 4.7, sales: 1890, image: "bodycare" },
      { id: 302, name: "积雪草舒缓爽肤水 150ml", price: 89, original_price: 119, tag: "满减", rating: 4.8, sales: 2340, image: "skincare" },
      { id: 303, name: "维C亮白面膜 5片装", price: 59, original_price: 79, tag: "买2送1", rating: 4.7, sales: 5621, image: "mask" },
      { id: 304, name: "哑光口红 #01 正红色", price: 79, original_price: 99, tag: "限时8折", rating: 4.8, sales: 3200, image: "lipstick" },
      { id: 305, name: "SPF50防晒霜 60ml", price: 109, original_price: 139, tag: "防晒季", rating: 4.9, sales: 4560, image: "skincare" }
    ]
  }
];

const activeRecTab = ref("hot");
const activeRecSection = computed(() => recommendSections.find(s => s.key === activeRecTab.value) || recommendSections[0]);
const recScrollRef = ref(null);

function scrollRec(dir) {
  if (!recScrollRef.value) return;
  recScrollRef.value.scrollBy({ left: dir * 240, behavior: "smooth" });
}

// Banner 自动轮播
let bannerTimer = null;
onMounted(() => {
  bannerTimer = setInterval(() => {
    currentBanner.value = (currentBanner.value + 1) % banners.length;
  }, 5000);
});
onUnmounted(() => { if (bannerTimer) clearInterval(bannerTimer); });

// ── 浮动 AI 助手 ──
const showFabChat = ref(false);
const fabInput = ref("");
const fabLoading = ref(false);
const fabMessages = ref([]);

function getFabReply(q) {
  if (q.includes("推荐") || q.includes("热门")) return "🔥 热销TOP3：①维C亮白面膜 ¥59 ②SPF50防晒霜 ¥109 ③玻尿酸精华液 ¥128，好评率超高！";
  if (q.includes("敏感") || q.includes("过敏")) return "敏感肌推荐积雪草舒缓爽肤水（¥89），含天然舒缓成分，温和不刺激～";
  if (q.includes("优惠") || q.includes("活动")) return "当前有新人满200减50优惠券 + 限时秒杀最高51%OFF，快去看看吧！";
  if (q.includes("退货") || q.includes("退款")) return "支持7天无理由退货，登录后可在“我的订单”中申请，运费由我们承担～";
  return "感谢您的咨询！请描述具体需求，我帮您推荐合适的产品～ 😊";
}

function handleFabQuick(q) {
  fabMessages.value.push({ role: "user", text: q });
  fabLoading.value = true;
  setTimeout(() => {
    fabMessages.value.push({ role: "bot", text: getFabReply(q) });
    fabLoading.value = false;
  }, 800);
}

function sendFabChat() {
  if (!fabInput.value.trim()) return;
  handleFabQuick(fabInput.value);
  fabInput.value = "";
}
</script>

<template>
  <div class="portal">
    <!-- 顶部导航栏 -->
    <header class="portal-header">
      <div class="header-inner">
        <div class="header-brand">
          <div class="brand-logo">
            <SvgIcon name="store" size="22" color="#fff" />
          </div>
          <span class="brand-name">美妆自营商城</span>
        </div>
        <div class="header-search">
          <input v-model="searchKeyword" placeholder="搜索商品、品牌、成分..." @keydown.enter="handleSearch" />
          <button class="search-btn" @click="handleSearch">
            <SvgIcon name="search" size="15" color="#fff" />
            <span>搜索</span>
          </button>
        </div>
        <div class="header-nav">
          <button class="nav-link" @click="handleLogin">
            <SvgIcon name="cart" size="18" />
            <span>购物车</span>
          </button>
          <button class="nav-link" @click="handleLogin">
            <SvgIcon name="clipboard" size="18" />
            <span>我的订单</span>
          </button>
          <button class="nav-link" @click="handleLogin">
            <SvgIcon name="mail" size="18" />
            <span>消息</span>
          </button>
          <button class="nav-link" @click="handleLogin">
            <SvgIcon name="user" size="18" />
            <span>个人中心</span>
          </button>
          <button class="login-btn" @click="handleLogin">
            登录 / 注册
          </button>
        </div>
      </div>
    </header>

    <!-- 主体：左侧分类 + 右侧内容 -->
    <div class="portal-body">
      <!-- 左侧分类侧边栏 -->
      <aside class="cat-sidebar">
        <div
          v-for="cat in categories" :key="cat.name"
          class="cat-item"
          :class="{ active: activeCategory === cat.name }"
          @click="activeCategory = activeCategory === cat.name ? '' : cat.name"
          @mouseenter="hoveredCategory = cat.name"
          @mouseleave="hoveredCategory = ''"
        >
          <SvgIcon :name="cat.icon" size="16" :color="activeCategory === cat.name ? '#fff' : '#555'" />
          <span>{{ cat.name }}</span>
          <SvgIcon name="chevronRight" size="12" :color="activeCategory === cat.name ? '#fff' : '#bbb'" />
          <!-- hover 展开子分类面板 -->
          <div v-if="hoveredCategory === cat.name" class="sub-panel">
            <div class="sub-panel-title">{{ cat.name }}</div>
            <div class="sub-list">
              <button
                v-for="sub in cat.subs" :key="sub"
                class="sub-item"
                @click.stop="activeCategory = cat.name"
              >{{ sub }}</button>
            </div>
          </div>
        </div>
      </aside>

      <!-- 右侧主内容区 -->
      <main class="main-content">
        <!-- Banner 轮播 -->
        <section class="banner-section" :style="{ background: banners[currentBanner].color }">
          <div class="banner-text">
            <h2>{{ banners[currentBanner].title }}</h2>
            <p>{{ banners[currentBanner].sub }}</p>
            <button class="banner-btn" @click="handleLogin">立即选购</button>
          </div>
          <div class="banner-dots">
            <span
              v-for="(b, i) in banners" :key="i"
              class="dot" :class="{ active: currentBanner === i }"
              @click="currentBanner = i"
            />
          </div>
        </section>

        <!-- 商品推荐滑动栏 -->
        <section class="recommend-section">
          <div class="recommend-header">
            <div class="recommend-tabs">
              <button
                v-for="sec in recommendSections" :key="sec.key"
                class="rec-tab"
                :class="{ active: activeRecTab === sec.key }"
                @click="activeRecTab = sec.key"
              >
                <span class="rec-tab-title" :style="activeRecTab === sec.key ? { color: sec.color } : {}">{{ sec.title }}</span>
                <span class="rec-tab-sub">{{ sec.subtitle }}</span>
              </button>
            </div>
            <div class="rec-nav">
              <button class="rec-arrow" @click="scrollRec(-1)">
                <SvgIcon name="chevronLeft" size="18" />
              </button>
              <button class="rec-arrow" @click="scrollRec(1)">
                <SvgIcon name="chevronRight" size="18" />
              </button>
            </div>
          </div>
          <div class="rec-scroll" ref="recScrollRef">
            <div
              v-for="item in activeRecSection.items" :key="item.id"
              class="rec-card"
              @click="handleBuy"
            >
              <div class="rec-image">
                <svg viewBox="0 0 24 24" width="40" height="40" v-html="productIcons[item.image] || productIcons.skincare" />
                <span class="rec-tag" :style="{ background: activeRecSection.color + '18', color: activeRecSection.color }">{{ item.tag }}</span>
              </div>
              <div class="rec-info">
                <h5>{{ item.name }}</h5>
                <div class="rec-meta">
                  <span class="rec-rating"><SvgIcon name="star" size="10" color="#f59e0b" />{{ item.rating }}</span>
                  <span class="rec-sales">{{ item.sales }}+人买</span>
                </div>
                <div class="rec-price-row">
                  <span class="rec-price">¥{{ item.price }}</span>
                  <span class="rec-original">¥{{ item.original_price }}</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        <!-- 商品区域 -->
        <section class="product-section">
          <div class="section-header">
            <h3>{{ activeCategory || '全部商品' }}</h3>
            <span class="product-count">共 {{ filteredProducts.length }} 件</span>
          </div>
          <div class="product-grid">
            <div v-for="p in filteredProducts" :key="p.id" class="product-card" @click="handleBuy">
              <div class="product-image">
                <svg viewBox="0 0 24 24" width="56" height="56" v-html="productIcons[p.image] || productIcons.skincare" />
                <div v-if="p.tags.length" class="product-tags">
                  <span v-for="tag in p.tags" :key="tag" class="product-tag">{{ tag }}</span>
                </div>
              </div>
              <div class="product-info">
                <h4>{{ p.name }}</h4>
                <div class="product-meta">
                  <span class="rating"><SvgIcon name="star" size="11" color="#f59e0b" />{{ p.rating }}</span>
                  <span class="sales">已售{{ p.sales }}+</span>
                </div>
                <div class="price-row">
                  <span class="price">¥{{ p.price }}</span>
                  <span class="original-price">¥{{ p.original_price }}</span>
                </div>
                <button class="buy-btn" @click.stop="handleBuy">
                  <SvgIcon name="cart" size="13" color="#fff" />
                  加入购物车
                </button>
              </div>
            </div>
          </div>
          <div v-if="filteredProducts.length === 0" class="empty-state">暂无该分类商品</div>
        </section>
      </main>
    </div>

    <!-- 底部 -->
    <footer class="portal-footer">
      <div class="footer-inner">
        <div class="footer-col">
          <SvgIcon name="shield" size="24" color="#14786c" />
          <h4>正品保障</h4>
          <p>品牌直采，100%正品</p>
        </div>
        <div class="footer-col">
          <SvgIcon name="truck" size="24" color="#14786c" />
          <h4>极速物流</h4>
          <p>下单24小时内发货</p>
        </div>
        <div class="footer-col">
          <SvgIcon name="refresh" size="24" color="#14786c" />
          <h4>无忧退换</h4>
          <p>7天无理由退换货</p>
        </div>
        <div class="footer-col">
          <SvgIcon name="messageSquare" size="24" color="#14786c" />
          <h4>专属客服</h4>
          <p>AI智能 + 人工客服</p>
        </div>
      </div>
      <p class="footer-copy">© 2026 美妆自营商城系统</p>
    </footer>

    <!-- 浮动 Coze AI 助手按钮 -->
    <div class="coze-fab" :class="{ open: showFabChat }" @click="showFabChat = !showFabChat">
      <span class="fab-icon">🤖</span>
      <span class="fab-label" v-if="!showFabChat">AI 导购</span>
    </div>

    <!-- 弹出聊天窗口 -->
    <Transition name="fab-chat">
      <div v-if="showFabChat" class="fab-chat-popup">
        <div class="fab-chat-header">
          <div class="fab-chat-title">
            <span>🤖 AI 智能导购</span>
            <span class="fab-coze-tag">Coze AI</span>
          </div>
          <button class="fab-chat-close" @click="showFabChat = false">✕</button>
        </div>
        <div class="fab-chat-body">
          <div class="fab-chat-welcome">
            <p>👋 您好！我是美妆商城 AI 导购助手</p>
            <p class="fab-sub">可以帮您推荐商品、解答护肤疑问、查询优惠活动</p>
          </div>
          <div class="fab-quick-btns">
            <button @click="handleFabQuick('推荐热门美妆产品')">✨ 热门推荐</button>
            <button @click="handleFabQuick('敏感肌肤适合什么')">🧴 敏感肌护肤</button>
            <button @click="handleFabQuick('当前有什么优惠活动')">🎉 优惠活动</button>
            <button @click="handleFabQuick('如何申请退货')">📦 退货政策</button>
          </div>
          <div v-for="(msg, i) in fabMessages" :key="i" class="fab-msg" :class="msg.role">
            <div class="fab-bubble">{{ msg.text }}</div>
          </div>
          <div v-if="fabLoading" class="fab-msg bot">
            <div class="fab-bubble typing"><span></span><span></span><span></span></div>
          </div>
        </div>
        <div class="fab-chat-input">
          <input v-model="fabInput" placeholder="输入您的问题..." @keyup.enter="sendFabChat" :disabled="fabLoading" />
          <button @click="sendFabChat" :disabled="fabLoading">发送</button>
        </div>
      </div>
    </Transition>
  </div>
</template>

<style scoped>
.portal { min-height: 100vh; background: #f5f5f7; display: flex; flex-direction: column; }

/* Header */
.portal-header { background: #1a1a2e; padding: 0; position: sticky; top: 0; z-index: 100; box-shadow: 0 2px 12px rgba(0,0,0,0.15); }
.header-inner { max-width: 1400px; margin: 0 auto; padding: 10px 20px; display: flex; align-items: center; gap: 20px; }
.header-brand { display: flex; align-items: center; gap: 8px; flex-shrink: 0; }
.brand-logo { width: 36px; height: 36px; border-radius: 8px; background: linear-gradient(135deg, #14786c, #17a698); display: flex; align-items: center; justify-content: center; }
.brand-name { font-size: 16px; font-weight: 700; color: #f1f5f9; white-space: nowrap; }

.header-search { flex: 1; max-width: 480px; display: flex; }
.header-search input { flex: 1; padding: 9px 14px; border: none; border-radius: 8px 0 0 8px; background: rgba(255,255,255,0.12); color: #fff; font-size: 13px; outline: none; }
.header-search input::placeholder { color: rgba(255,255,255,0.4); }
.header-search input:focus { background: rgba(255,255,255,0.18); }
.search-btn { padding: 9px 18px; border: none; border-radius: 0 8px 8px 0; background: linear-gradient(135deg, #14786c, #17a698); color: #fff; cursor: pointer; font-size: 13px; font-weight: 600; display: flex; align-items: center; gap: 5px; }

.header-nav { display: flex; align-items: center; gap: 4px; flex-shrink: 0; }
.nav-link { display: flex; flex-direction: column; align-items: center; gap: 2px; padding: 4px 10px; border: none; background: transparent; color: rgba(255,255,255,0.7); cursor: pointer; font-size: 11px; border-radius: 6px; transition: 160ms; }
.nav-link:hover { color: #fff; background: rgba(255,255,255,0.08); }
.login-btn { padding: 7px 16px; border: 1px solid rgba(255,255,255,0.25); border-radius: 8px; background: transparent; color: #e2e8f0; cursor: pointer; font-size: 13px; font-weight: 500; margin-left: 8px; transition: 160ms; }
.login-btn:hover { background: rgba(255,255,255,0.1); border-color: rgba(255,255,255,0.4); }

/* Body */
.portal-body { display: flex; max-width: 1400px; width: 100%; margin: 0 auto; flex: 1; }

/* Left Sidebar */
.cat-sidebar { width: 200px; background: #fff; border-right: 1px solid #eee; flex-shrink: 0; overflow-y: auto; padding: 8px 0; }
.cat-item { display: flex; align-items: center; gap: 8px; padding: 12px 16px; cursor: pointer; font-size: 13px; position: relative; transition: 160ms; border-left: 3px solid transparent; }
.cat-item:hover { background: #f8f9fa; }
.cat-item.active { background: #14786c; color: #fff; border-left-color: #0e5d54; }
.cat-item > svg:last-child { margin-left: auto; }

.sub-panel { position: absolute; left: 100%; top: 0; width: 240px; background: #fff; border: 1px solid #eee; border-radius: 0 12px 12px 0; box-shadow: 8px 4px 20px rgba(0,0,0,0.08); padding: 16px; z-index: 50; }
.sub-panel-title { font-size: 14px; font-weight: 600; margin-bottom: 12px; color: #14786c; padding-bottom: 8px; border-bottom: 1px solid #f0f0f0; }
.sub-list { display: flex; flex-wrap: wrap; gap: 8px; }
.sub-item { padding: 6px 14px; border-radius: 16px; border: 1px solid #e5e7eb; background: #fff; cursor: pointer; font-size: 12px; transition: 160ms; }
.sub-item:hover { border-color: #14786c; color: #14786c; background: rgba(20,120,108,0.04); }

/* Main Content */
.main-content { flex: 1; padding: 16px 20px; min-width: 0; }

/* Banner */
.banner-section { border-radius: 14px; padding: 40px 32px; color: #fff; position: relative; margin-bottom: 20px; }
.banner-text h2 { font-size: 26px; font-weight: 700; margin: 0 0 8px; }
.banner-text p { font-size: 14px; opacity: 0.85; margin: 0 0 18px; }
.banner-btn { padding: 10px 28px; border-radius: 10px; border: 2px solid rgba(255,255,255,0.5); background: rgba(255,255,255,0.15); color: #fff; cursor: pointer; font-size: 14px; font-weight: 600; backdrop-filter: blur(8px); transition: 200ms; }
.banner-btn:hover { background: rgba(255,255,255,0.3); border-color: #fff; }
.banner-dots { position: absolute; bottom: 16px; right: 24px; display: flex; gap: 6px; }
.dot { width: 8px; height: 8px; border-radius: 50%; background: rgba(255,255,255,0.4); cursor: pointer; transition: 160ms; }
.dot.active { background: #fff; width: 20px; border-radius: 4px; }

/* Products */
.product-section { }
.section-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 16px; }
.section-header h3 { font-size: 18px; margin: 0; }
.product-count { font-size: 13px; color: #999; }

.product-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(200px, 1fr)); gap: 14px; }
.product-card { border-radius: 12px; background: #fff; border: 1px solid #eee; overflow: hidden; cursor: pointer; transition: 200ms; }
.product-card:hover { box-shadow: 0 6px 20px rgba(0,0,0,0.08); transform: translateY(-2px); }

.product-image { height: 120px; display: flex; align-items: center; justify-content: center; background: #fafbfc; position: relative; }
.product-tags { position: absolute; top: 8px; left: 8px; display: flex; gap: 4px; }
.product-tag { padding: 2px 7px; border-radius: 4px; background: rgba(196,87,87,0.1); color: #c45757; font-size: 10px; font-weight: 600; }

.product-info { padding: 12px; }
.product-info h4 { margin: 0 0 6px; font-size: 13px; line-height: 1.4; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.product-meta { display: flex; gap: 10px; font-size: 11px; color: #999; margin-bottom: 6px; }
.rating { display: flex; align-items: center; gap: 2px; color: #f59e0b; }

.price-row { display: flex; align-items: baseline; gap: 6px; margin-bottom: 8px; }
.price { font-size: 18px; font-weight: 700; color: #c45757; }
.original-price { font-size: 11px; color: #ccc; text-decoration: line-through; }

.buy-btn { width: 100%; padding: 8px; border-radius: 6px; border: none; background: linear-gradient(135deg, #14786c, #17a698); color: #fff; cursor: pointer; font-size: 12px; font-weight: 600; display: flex; align-items: center; justify-content: center; gap: 5px; transition: 160ms; }
.buy-btn:hover { opacity: 0.9; }

.empty-state { text-align: center; padding: 48px; color: #999; font-size: 14px; }

/* 商品推荐滑动栏 */
.recommend-section { margin-bottom: 24px; }
.recommend-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 14px; }
.recommend-tabs { display: flex; gap: 4px; }
.rec-tab { display: flex; flex-direction: column; gap: 2px; padding: 8px 20px; border-radius: 10px; border: 1px solid #eee; background: #fff; cursor: pointer; transition: 160ms; text-align: left; }
.rec-tab:hover { border-color: #ddd; background: #fafafa; }
.rec-tab.active { border-color: transparent; background: #fff; box-shadow: 0 2px 12px rgba(0,0,0,0.06); }
.rec-tab-title { font-size: 15px; font-weight: 700; color: #333; }
.rec-tab-sub { font-size: 11px; color: #999; }
.rec-nav { display: flex; gap: 6px; }
.rec-arrow { width: 32px; height: 32px; border-radius: 50%; border: 1px solid #eee; background: #fff; cursor: pointer; display: flex; align-items: center; justify-content: center; transition: 160ms; }
.rec-arrow:hover { background: #f5f5f5; border-color: #ddd; }

.rec-scroll { display: flex; gap: 14px; overflow-x: auto; scroll-behavior: smooth; padding: 4px 0 8px; scrollbar-width: none; }
.rec-scroll::-webkit-scrollbar { display: none; }
.rec-card { flex: 0 0 180px; border-radius: 12px; background: #fff; border: 1px solid #eee; overflow: hidden; cursor: pointer; transition: 200ms; }
.rec-card:hover { box-shadow: 0 4px 16px rgba(0,0,0,0.08); transform: translateY(-2px); }
.rec-image { height: 90px; display: flex; align-items: center; justify-content: center; background: linear-gradient(135deg, #f8f9fa, #f0f2f5); position: relative; }
.rec-tag { position: absolute; top: 6px; left: 6px; padding: 2px 8px; border-radius: 4px; font-size: 10px; font-weight: 600; }
.rec-info { padding: 10px 12px; }
.rec-info h5 { margin: 0 0 4px; font-size: 12px; line-height: 1.4; display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.rec-meta { display: flex; gap: 8px; font-size: 10px; color: #999; margin-bottom: 4px; }
.rec-rating { display: flex; align-items: center; gap: 2px; color: #f59e0b; }
.rec-price-row { display: flex; align-items: baseline; gap: 4px; }
.rec-price { font-size: 16px; font-weight: 700; color: #c45757; }
.rec-original { font-size: 10px; color: #ccc; text-decoration: line-through; }

/* Footer */
.portal-footer { background: #1a1a2e; color: #e2e8f0; padding: 36px 20px 16px; margin-top: auto; }
.footer-inner { max-width: 1400px; margin: 0 auto; display: grid; grid-template-columns: repeat(4, 1fr); gap: 24px; margin-bottom: 20px; }
.footer-col { display: flex; flex-direction: column; align-items: center; text-align: center; gap: 6px; }
.footer-col h4 { font-size: 14px; margin: 0; }
.footer-col p { font-size: 12px; color: #94a3b8; margin: 0; }
.footer-copy { text-align: center; font-size: 12px; color: #64748b; border-top: 1px solid rgba(255,255,255,0.08); padding-top: 16px; }

@media (max-width: 900px) {
  .cat-sidebar { width: 60px; }
  .cat-item span, .cat-item > svg:last-child { display: none; }
  .cat-item { justify-content: center; padding: 12px 8px; }
  .sub-panel { display: none; }
  .header-nav .nav-link span { display: none; }
  .product-grid { grid-template-columns: repeat(2, 1fr); }
}
@media (max-width: 600px) {
  .cat-sidebar { display: none; }
  .header-search { max-width: 100%; }
  .product-grid { grid-template-columns: 1fr; }
}

/* ═══ 浮动 Coze AI 助手 ═══ */
.coze-fab { position: fixed; bottom: 24px; right: 24px; z-index: 9999; display: flex; align-items: center; gap: 8px; padding: 12px 20px; border-radius: 50px; background: linear-gradient(135deg, #6c5ce7, #a29bfe); color: #fff; cursor: pointer; box-shadow: 0 6px 24px rgba(108,92,231,0.4); transition: all 200ms; font-size: 14px; font-weight: 600; }
.coze-fab:hover { transform: translateY(-2px); box-shadow: 0 8px 32px rgba(108,92,231,0.5); }
.coze-fab.open { padding: 12px; border-radius: 50%; }
.fab-icon { font-size: 20px; }
.fab-label { font-size: 13px; }

/* 弹出聊天窗口 */
.fab-chat-popup { position: fixed; bottom: 90px; right: 24px; z-index: 9998; width: 380px; max-height: 520px; background: #fff; border-radius: 16px; box-shadow: 0 12px 48px rgba(0,0,0,0.18); display: flex; flex-direction: column; overflow: hidden; }
.fab-chat-header { display: flex; align-items: center; justify-content: space-between; padding: 14px 16px; background: linear-gradient(135deg, #6c5ce7, #a29bfe); color: #fff; }
.fab-chat-title { display: flex; align-items: center; gap: 8px; font-size: 14px; font-weight: 600; }
.fab-coze-tag { padding: 2px 8px; border-radius: 10px; background: rgba(255,255,255,0.2); font-size: 10px; font-weight: 700; }
.fab-chat-close { background: none; border: none; color: #fff; font-size: 18px; cursor: pointer; padding: 0 4px; }

.fab-chat-body { flex: 1; overflow-y: auto; padding: 14px; display: flex; flex-direction: column; gap: 10px; max-height: 360px; }
.fab-chat-welcome { text-align: center; padding: 10px 0; }
.fab-chat-welcome p { margin: 0; font-size: 14px; color: #333; }
.fab-sub { font-size: 12px; color: #999; margin-top: 4px; }
.fab-quick-btns { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
.fab-quick-btns button { padding: 6px 12px; border-radius: 16px; border: 1px solid #e8e8ec; background: #f8f8fc; cursor: pointer; font-size: 12px; color: #6c5ce7; font-weight: 500; transition: 160ms; }
.fab-quick-btns button:hover { background: #6c5ce7; color: #fff; border-color: #6c5ce7; }

.fab-msg { display: flex; }
.fab-msg.user { justify-content: flex-end; }
.fab-msg.bot { justify-content: flex-start; }
.fab-bubble { max-width: 85%; padding: 10px 14px; border-radius: 14px; font-size: 13px; line-height: 1.5; }
.fab-msg.bot .fab-bubble { background: #f0f0f7; color: #333; border-bottom-left-radius: 4px; }
.fab-msg.user .fab-bubble { background: linear-gradient(135deg, #6c5ce7, #a29bfe); color: #fff; border-bottom-right-radius: 4px; }

.fab-bubble.typing { display: flex; gap: 4px; align-items: center; padding: 14px 18px; }
.fab-bubble.typing span { width: 7px; height: 7px; border-radius: 50%; background: #a29bfe; animation: fabTyping 1.4s infinite; }
.fab-bubble.typing span:nth-child(2) { animation-delay: 0.2s; }
.fab-bubble.typing span:nth-child(3) { animation-delay: 0.4s; }
@keyframes fabTyping { 0%, 60%, 100% { transform: translateY(0); opacity: 0.4; } 30% { transform: translateY(-6px); opacity: 1; } }

.fab-chat-input { display: flex; gap: 6px; padding: 10px 14px; border-top: 1px solid #f0f0f0; }
.fab-chat-input input { flex: 1; padding: 9px 14px; border-radius: 20px; border: 1px solid #e8e8ec; font-size: 13px; outline: none; }
.fab-chat-input input:focus { border-color: #a29bfe; }
.fab-chat-input button { padding: 8px 16px; border-radius: 20px; border: none; background: linear-gradient(135deg, #6c5ce7, #a29bfe); color: #fff; cursor: pointer; font-size: 13px; font-weight: 600; }
.fab-chat-input button:disabled { opacity: 0.6; cursor: not-allowed; }

/* 动画 */
.fab-chat-enter-active { transition: all 250ms ease-out; }
.fab-chat-leave-active { transition: all 200ms ease-in; }
.fab-chat-enter-from, .fab-chat-leave-to { opacity: 0; transform: translateY(16px) scale(0.95); }

@media (max-width: 480px) {
  .fab-chat-popup { width: calc(100vw - 32px); right: 16px; bottom: 80px; }
  .coze-fab { bottom: 16px; right: 16px; }
}
</style>
