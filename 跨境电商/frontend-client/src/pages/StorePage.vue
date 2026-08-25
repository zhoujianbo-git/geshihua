<script setup>
import { ref, computed, onMounted } from "vue";
import SvgIcon from "../components/SvgIcon.vue";

// ── 分类侧边栏 ──
const categories = [
  { name: "护肤品", icon: "heart", subs: ["爽肤水", "面霜", "乳液", "眼霜", "防晒"] },
  { name: "精华液", icon: "zap", subs: ["美白精华", "抗老精华", "保湿精华", "修护精华"] },
  { name: "面膜", icon: "layers", subs: ["补水面膜", "美白面膜", "清洁面膜", "抗皱面膜"] },
  { name: "彩妆", icon: "star", subs: ["口红", "眼影", "粉底", "腮红", "睫毛膏"] },
  { name: "身体护理", icon: "droplet", subs: ["身体乳", "护手霜", "沐浴露", "磨砂膏"] },
  { name: "洁面", icon: "sun", subs: ["洁面乳", "洁面泡沫", "卸妆水", "卸妆油"] },
  { name: "香氛", icon: "wind", subs: ["女士香水", "男士香水", "香薰", "身体喷雾"] },
  { name: "套装", icon: "gift", subs: ["护肤套装", "彩妆套装", "旅行套装", "礼盒装"] }
];

const hoveredCategory = ref(null);
const selectedCategory = ref("");

function selectCategory(cat) {
  selectedCategory.value = selectedCategory.value === cat.name ? "" : cat.name;
}
function selectSub(sub) {
  selectedCategory.value = sub;
  hoveredCategory.value = null;
}
function clearCategory() {
  selectedCategory.value = "";
}

// ── 商品数据 ──
const searchKeyword = ref("");
const products = ref([
  { id: 1, name: "积雪草舒缓爽肤水 150ml", category: "护肤品", price: 89, original_price: 119, rating: 4.8, sales: 2340, stock: 120, image: "https://images.unsplash.com/photo-1556228578-0d85b1a4d571?w=300&h=300&fit=crop", tags: ["热销", "敏感肌"], role: "敏感肌教护" },
  { id: 2, name: "玻尿酸精华液 30ml", category: "精华液", price: 128, original_price: 168, rating: 4.9, sales: 1856, stock: 850, image: "https://images.unsplash.com/photo-1620916566398-39f1143ab7be?w=300&h=300&fit=crop", tags: ["新品"], role: "深层补水" },
  { id: 3, name: "维C亮白面膜 5片装", category: "面膜", price: 59, original_price: 79, rating: 4.7, sales: 5621, stock: 200, image: "https://images.unsplash.com/photo-1596755388938-4da3d3a8e03f?w=300&h=300&fit=crop", tags: ["热销", "爆款"], role: "美白淡斑" },
  { id: 4, name: "视黄醇抗皱面霜 50ml", category: "护肤品", price: 198, original_price: 258, rating: 4.6, sales: 890, stock: 430, image: "https://images.unsplash.com/photo-1611930022073-b7a4ba5fcccd?w=300&h=300&fit=crop", tags: ["抗老"], role: "抗裒修护" },
  { id: 5, name: "哑光口红 #01 正红色", category: "彩妆", price: 79, original_price: 99, rating: 4.8, sales: 3200, stock: 65, image: "https://images.unsplash.com/photo-1586495777744-4413f2106298?w=300&h=300&fit=crop", tags: ["热销"], role: "气场全开" },
  { id: 6, name: "12色大地眼影盘", category: "彩妆", price: 149, original_price: 189, rating: 4.5, sales: 1230, stock: 380, image: "https://images.unsplash.com/photo-1583241800698-9c2e4fa00e13?w=300&h=300&fit=crop", tags: [], role: "日常妆容" },
  { id: 7, name: "SPF50防晒霜 60ml", category: "护肤品", price: 109, original_price: 139, rating: 4.9, sales: 4560, stock: 1200, image: "https://images.unsplash.com/photo-1556227702-d1e4e7b5c232?w=300&h=300&fit=crop", tags: ["夏季必备"], role: "户外防护" },
  { id: 8, name: "乳木果身体乳 250ml", category: "身体护理", price: 69, original_price: 89, rating: 4.7, sales: 1890, stock: 90, image: "https://images.unsplash.com/photo-1608248543803-ba4f8c70ae0b?w=300&h=300&fit=crop", tags: [], role: "全身滋润" },
  { id: 9, name: "玫瑰护手霜 75ml", category: "身体护理", price: 39, original_price: 49, rating: 4.6, sales: 3450, stock: 560, image: "https://images.unsplash.com/photo-1571781926291-c477ebfd024b?w=300&h=300&fit=crop", tags: ["好评如潮"], role: "花香护肤" },
  { id: 10, name: "烟酰胺美白精华 30ml", category: "精华液", price: 158, original_price: 198, rating: 4.8, sales: 2100, stock: 50, image: "https://images.unsplash.com/photo-1598440947619-2c35fc9aa908?w=300&h=300&fit=crop", tags: ["美白", "库存紧张"], role: "透亮肤色" },
  { id: 11, name: "花香调香水 50ml", category: "香氛", price: 268, original_price: 328, rating: 4.5, sales: 780, stock: 220, image: "https://images.unsplash.com/photo-1541643600914-78b084683601?w=300&h=300&fit=crop", tags: [], role: "魅力香氛" },
  { id: 12, name: "A款礼盒套装", category: "套装", price: 399, original_price: 499, rating: 4.9, sales: 456, stock: 180, image: "https://images.unsplash.com/photo-1549465220-1a8b9238f100?w=300&h=300&fit=crop", tags: ["送礼首选"], role: "精致礼物" }
]);

const filteredProducts = computed(() => {
  return products.value.filter(p => {
    if (selectedCategory.value) {
      const cat = categories.find(c => c.name === selectedCategory.value);
      if (cat) {
        if (p.category !== cat.name && !cat.subs.includes(selectedCategory.value)) return false;
      } else {
        if (p.category !== selectedCategory.value) return false;
      }
    }
    if (searchKeyword.value) {
      const kw = searchKeyword.value.toLowerCase();
      if (!p.name.toLowerCase().includes(kw) && !p.category.includes(kw)) return false;
    }
    return true;
  });
});

const allCategories = computed(() => [...new Set(products.value.map(p => p.category))]);

function addToCart(product) { alert(`已将"${product.name}"加入购物车`); }
function buyNow(product) { alert(`立即购买：${product.name}，¥${product.price}`); }

// 推荐滑动栏
const recSections = [
  { key: "guess", title: "猜你喜欢", icon: "✨", items: [
    { id: 501, name: "玻尿酸精华液 30ml", price: 128, original_price: 168, rating: 4.9, emoji: "💧", tag: "智能推荐" },
    { id: 502, name: "积雪草舒缓爽肤水", price: 89, original_price: 119, rating: 4.8, emoji: "🧴", tag: "为您精选" },
    { id: 503, name: "维C亮白面膜 5片装", price: 59, original_price: 79, rating: 4.7, emoji: "✨", tag: "热销" },
    { id: 504, name: "SPF50防晒霜 60ml", price: 109, original_price: 139, rating: 4.9, emoji: "☀️", tag: "夏季必备" }
  ]},
  { key: "hot", title: "热销排行", icon: "🔥", items: [
    { id: 601, name: "维C亮白面膜 5片装", price: 59, original_price: 79, rating: 4.7, emoji: "✨", tag: "销量TOP1" },
    { id: 602, name: "SPF50防晒霜 60ml", price: 109, original_price: 139, rating: 4.9, emoji: "☀️", tag: "TOP2" },
    { id: 603, name: "玫瑰护手霜 75ml", price: 39, original_price: 49, rating: 4.6, emoji: "🌹", tag: "TOP3" },
    { id: 604, name: "哑光口红 #01", price: 79, original_price: 99, rating: 4.8, emoji: "💄", tag: "TOP4" }
  ]}
];
const activeRec = ref("guess");
const activeRecSection = computed(() => recSections.find(s => s.key === activeRec.value));
const recScrollRef = ref(null);
function scrollRec(dir) { recScrollRef.value?.scrollBy({ left: dir * 220, behavior: "smooth" }); }

// 限时秒杀
const flashDeals = [
  { name: "乳木果身体乳", price: 49, original: 89, discount: "45%OFF", endIn: "02:15:33", gradient: "linear-gradient(135deg, #ff6b6b, #ee5a24)" },
  { name: "玫瑰护手霜", price: 29, original: 49, discount: "41%OFF", endIn: "02:15:33", gradient: "linear-gradient(135deg, #a29bfe, #6c5ce7)" },
  { name: "维C亮白面膜", price: 39, original: 79, discount: "51%OFF", endIn: "05:30:12", gradient: "linear-gradient(135deg, #00cec9, #0984e3)" }
];

// ── Coze 机器人配置 ──
// 在 Coze 平台(https://www.coze.com)创建机器人后，将 BOT_ID 和 API_KEY 填入下方
const COZE_BOT_ID = "";       // 填入你的 Coze Bot ID
const COZE_API_KEY = "";      // 填入你的 Coze API Key
const COZE_API_BASE = "https://api.coze.com"; // Coze API 地址
const useCozeBot = ref(!!COZE_BOT_ID); // 有 bot_id 时自动启用 Coze 模式

// ── 聊天助手 ──
const chatMessages = ref([
  { role: "bot", text: "您好！我是美妆智能助手，有任何护肤或产品问题都可以问我哦～ 💄" }
]);
const chatInput = ref("");
const chatOpen = ref(true);
const chatLoading = ref(false);

// ── Coze API 对话 ──
async function sendToCoze(userMessage) {
  chatLoading.value = true;
  try {
    const resp = await fetch(`${COZE_API_BASE}/v3/chat`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "Authorization": `Bearer ${COZE_API_KEY}`
      },
      body: JSON.stringify({
        bot_id: COZE_BOT_ID,
        user_id: "mall_user",
        conversation_id: "",
        chat_history: [],
        stream: false,
        custom_variables: {},
        query: userMessage
      })
    });
    const data = await resp.json();
    if (data.messages && data.messages.length > 0) {
      const botReply = data.messages.find(m => m.role === "assistant");
      return botReply?.content || "抱歉，我暂时无法回答这个问题。";
    }
    return "抱歉，我暂时无法回答这个问题。请尝试换个问题或联系客服。";
  } catch (e) {
    console.error("Coze API 调用失败:", e);
    return "网络异常，请稍后再试或联系人工客服。";
  } finally {
    chatLoading.value = false;
  }
}

// ── 本地智能回复（无 Coze 时的回退逻辑） ──
function getLocalReply(q) {
  if (q.includes("敏感") || q.includes("过敏")) {
    return "敏感肌建议选我们的积雪草系列，温和不刺激，含天然舒缓成分。推荐积雪草舒缓爽肤水，¥89起～";
  } else if (q.includes("美白") || q.includes("白")) {
    return "美白推荐烟酰胺美白精华（¥158）和维C亮白面膜（¥59），搭配使用效果更佳！2-4周可见肤色提亮～";
  } else if (q.includes("推荐") || q.includes("什么好")) {
    return "热销TOP3推荐：①维C亮白面膜 ¥59 ②SPF50防晒霜 ¥109 ③玻尿酸精华液 ¥128，都是好评率超高的明星产品！";
  } else if (q.includes("订单") || q.includes("物流")) {
    return "您可以在“我的订单”页面查看物流状态，如有问题可联系人工客服为您处理～";
  } else if (q.includes("退货") || q.includes("退款")) {
    return "支持7天无理由退货，请在“我的订单”中申请退货，运费由我们承担哦～";
  } else if (q.includes("优惠") || q.includes("活动") || q.includes("券")) {
    return "当前有新人专享满200减50优惠券，还有每日限时秒杀活动，折扣最高51%OFF！";
  }
  return "感谢您的咨询！建议您查看我们的商品分类，或描述具体需求我帮您推荐合适的产品～ 😊";
}

async function sendChat() {
  if (!chatInput.value.trim()) return;
  chatMessages.value.push({ role: "user", text: chatInput.value });
  const q = chatInput.value;
  chatInput.value = "";
  if (useCozeBot.value) {
    // Coze 机器人模式
    const reply = await sendToCoze(q);
    chatMessages.value.push({ role: "bot", text: reply });
  } else {
    // 本地智能回复模式
    setTimeout(() => {
      chatMessages.value.push({ role: "bot", text: getLocalReply(q) });
    }, 600);
  }
}
</script>

<template>
  <div class="store-page">
    <div class="store-layout">
      <!-- 左侧分类侧边栏 -->
      <aside class="store-sidebar">
        <div class="sidebar-title">
          <SvgIcon name="grid" size="16" color="#e17055" />
          <span>全部分类</span>
        </div>
        <div v-if="selectedCategory" class="back-all" @click="clearCategory">
          <SvgIcon name="chevronLeft" size="14" />
          <span>返回全部商品</span>
        </div>
        <div class="cat-list">
          <div
            v-for="cat in categories" :key="cat.name"
            class="cat-item"
            :class="{ active: selectedCategory === cat.name }"
            @mouseenter="hoveredCategory = cat"
            @mouseleave="hoveredCategory = null"
            @click="selectCategory(cat)"
          >
            <SvgIcon :name="cat.icon" size="15" />
            <span>{{ cat.name }}</span>
            <SvgIcon name="chevronRight" size="13" color="#ccc" />
            <div v-if="hoveredCategory === cat" class="sub-panel">
              <div class="sub-panel-header">{{ cat.name }}</div>
              <div class="sub-tags">
                <button v-for="sub in cat.subs" :key="sub" class="sub-tag" :class="{ active: selectedCategory === sub }" @click.stop="selectSub(sub)">{{ sub }}</button>
              </div>
            </div>
          </div>
        </div>
      </aside>

      <!-- 中间商品区 -->
      <main class="store-main">
        <!-- 限时秒杀 -->
        <section class="flash-section">
          <div class="flash-header">
            <span class="flash-title">⚡ 限时秒杀</span>
            <span class="flash-countdown">距离结束 <strong>{{ flashDeals[0].endIn }}</strong></span>
          </div>
          <div class="flash-grid">
            <div v-for="deal in flashDeals" :key="deal.name" class="flash-card">
              <div class="flash-visual" :style="{ background: deal.gradient }">
                <span class="flash-discount-badge">{{ deal.discount }}</span>
              </div>
              <div class="flash-info">
                <h5>{{ deal.name }}</h5>
                <div class="flash-price-row">
                  <span class="flash-price">¥{{ deal.price }}</span>
                  <span class="flash-original">¥{{ deal.original }}</span>
                </div>
              </div>
              <button class="flash-btn" @click="alert('秒杀：' + deal.name)">抢购</button>
            </div>
          </div>
        </section>

        <!-- 推荐栏 -->
        <section class="store-rec">
          <div class="store-rec-header">
            <div class="store-rec-tabs">
              <button v-for="s in recSections" :key="s.key" class="store-rec-tab" :class="{ active: activeRec === s.key }" @click="activeRec = s.key">{{ s.icon }} {{ s.title }}</button>
            </div>
            <div class="store-rec-nav">
              <button class="store-rec-arrow" @click="scrollRec(-1)"><SvgIcon name="chevronLeft" size="16" /></button>
              <button class="store-rec-arrow" @click="scrollRec(1)"><SvgIcon name="chevronRight" size="16" /></button>
            </div>
          </div>
          <div class="store-rec-scroll" ref="recScrollRef">
            <div v-for="item in activeRecSection.items" :key="item.id" class="store-rec-card" @click="buyNow(item)">
              <div class="store-rec-image">
                <span class="store-rec-emoji">{{ item.emoji }}</span>
                <span class="store-rec-tag">{{ item.tag }}</span>
              </div>
              <div class="store-rec-info">
                <h5>{{ item.name }}</h5>
                <div class="store-rec-price">
                  <span class="store-rec-current">¥{{ item.price }}</span>
                  <span class="store-rec-old">¥{{ item.original_price }}</span>
                </div>
              </div>
            </div>
          </div>
        </section>

        <!-- 搜索栏 -->
        <div class="store-toolbar">
          <div class="search-box">
            <SvgIcon name="search" size="16" color="#999" />
            <input v-model="searchKeyword" placeholder="搜索商品名称..." />
          </div>
          <div class="filter-chips">
            <button class="chip" :class="{ active: !selectedCategory }" @click="selectedCategory = ''">全部</button>
            <button v-for="c in allCategories" :key="c" class="chip" :class="{ active: selectedCategory === c }" @click="selectedCategory = c">{{ c }}</button>
          </div>
        </div>

        <!-- 商品网格 -->
        <div class="product-grid">
          <div v-for="p in filteredProducts" :key="p.id" class="product-card">
            <div class="product-image">
              <img :src="p.image" :alt="p.name" class="product-img" loading="lazy" />
              <div v-if="p.tags.length" class="product-tags">
                <span v-for="tag in p.tags" :key="tag" class="product-tag">{{ tag }}</span>
              </div>
              <div class="product-role-badge">{{ p.role }}</div>
            </div>
            <div class="product-info">
              <h4 class="product-name">{{ p.name }}</h4>
              <div class="product-meta">
                <span class="product-rating">⭐ {{ p.rating }}</span>
                <span class="product-sales">已售{{ p.sales }}+</span>
              </div>
              <div class="product-price-row">
                <span class="product-price">¥{{ p.price }}</span>
                <span class="product-original-price">¥{{ p.original_price }}</span>
                <span class="product-discount">{{ Math.round((1 - p.price / p.original_price) * 100) }}%OFF</span>
              </div>
              <div class="product-actions">
                <button class="btn-cart" @click="addToCart(p)"><SvgIcon name="cart" size="13" /> 加入购物车</button>
                <button class="btn-buy" @click="buyNow(p)">立即购买</button>
              </div>
            </div>
          </div>
        </div>
        <div v-if="filteredProducts.length === 0" class="empty-store">
          <SvgIcon name="package" size="40" color="#ddd" />
          <p>没有找到匹配的商品</p>
          <button class="back-btn" @click="clearCategory">← 返回全部商品</button>
        </div>
      </main>

      <!-- 右侧聊天助手 -->
      <aside class="chat-panel" :class="{ collapsed: !chatOpen }">
        <div class="chat-header" @click="chatOpen = !chatOpen">
          <div class="chat-title">
            <span class="chat-dot"></span>
            <span>💬 智能客服</span>
            <span v-if="useCozeBot" class="coze-badge">Coze AI</span>
          </div>
          <button class="chat-toggle">{{ chatOpen ? '−' : '+' }}</button>
        </div>
        <div v-if="chatOpen" class="chat-body">
          <!-- 快捷提问 -->
          <div class="chat-quick-chips">
            <button class="quick-chip" @click="chatInput = '推荐热门产品'; sendChat()">✨ 热门推荐</button>
            <button class="quick-chip" @click="chatInput = '有什么优惠活动'; sendChat()">🎉 优惠活动</button>
            <button class="quick-chip" @click="chatInput = '如何退货退款'; sendChat()">📦 退货政策</button>
          </div>
          <div class="chat-messages">
            <div v-for="(msg, i) in chatMessages" :key="i" class="chat-msg" :class="msg.role">
              <div class="chat-bubble">{{ msg.text }}</div>
            </div>
            <div v-if="chatLoading" class="chat-msg bot">
              <div class="chat-bubble typing">
                <span class="dot"></span><span class="dot"></span><span class="dot"></span>
              </div>
            </div>
          </div>
          <div class="chat-input-area">
            <input v-model="chatInput" placeholder="输入您的问题..." @keyup.enter="sendChat" :disabled="chatLoading" />
            <button class="chat-send" @click="sendChat" :disabled="chatLoading">{{ chatLoading ? '...' : '发送' }}</button>
          </div>
          <div class="chat-footer-hint" v-if="useCozeBot">
            <span>⚡ Powered by Coze AI</span>
          </div>
        </div>
      </aside>
    </div>
  </div>
</template>

<style scoped>
.store-page { height: 100%; overflow-y: auto; }
.store-layout { display: grid; grid-template-columns: 180px 1fr 300px; gap: 14px; }

/* 左侧分类侧边栏 */
.store-sidebar { background: linear-gradient(180deg, #fff, #fef9f7); border-radius: 14px; padding: 10px; height: fit-content; position: sticky; top: 0; border: 1px solid rgba(225,112,85,0.1); }
.sidebar-title { display: flex; align-items: center; gap: 6px; padding: 8px 10px; font-size: 14px; font-weight: 700; color: #2d3436; margin-bottom: 4px; }
.back-all { display: flex; align-items: center; gap: 6px; padding: 8px 10px; margin: 4px 0 8px; border-radius: 8px; background: linear-gradient(135deg, #e17055, #d63031); color: #fff; font-size: 12px; font-weight: 600; cursor: pointer; transition: 160ms; }
.back-all:hover { opacity: 0.9; }
.cat-list { display: flex; flex-direction: column; gap: 2px; }
.cat-item { display: flex; align-items: center; gap: 8px; padding: 9px 10px; border-radius: 8px; cursor: pointer; font-size: 13px; color: #555; transition: 160ms; position: relative; }
.cat-item:hover { background: rgba(225,112,85,0.06); color: #e17055; }
.cat-item.active { background: linear-gradient(135deg, rgba(225,112,85,0.1), rgba(253,121,168,0.08)); color: #e17055; font-weight: 600; }
.cat-item span { flex: 1; }

.sub-panel { position: absolute; left: 100%; top: -4px; margin-left: 8px; background: #fff; border-radius: 12px; box-shadow: 0 8px 32px rgba(225,112,85,0.15); padding: 14px; min-width: 260px; z-index: 50; border: 1px solid rgba(225,112,85,0.15); }
.sub-panel-header { font-size: 13px; font-weight: 700; color: #e17055; margin-bottom: 10px; padding-bottom: 8px; border-bottom: 1px solid #ffeaa7; }
.sub-tags { display: flex; flex-wrap: wrap; gap: 6px; }
.sub-tag { padding: 5px 12px; border-radius: 14px; border: 1px solid #ffe0d6; background: #fff5f2; cursor: pointer; font-size: 12px; color: #636e72; transition: 160ms; }
.sub-tag:hover { border-color: #e17055; color: #e17055; background: #ffeaa7; }
.sub-tag.active { background: #e17055; color: #fff; border-color: transparent; }

/* 中间商品区 */
.store-main { min-width: 0; }
.store-toolbar { display: flex; flex-direction: column; gap: 8px; margin-bottom: 14px; }
.search-box { display: flex; align-items: center; gap: 8px; padding: 9px 14px; border-radius: 24px; border: 1px solid #ffe0d6; background: #fff; }
.search-box input { border: none; outline: none; flex: 1; font-size: 13px; background: transparent; }
.filter-chips { display: flex; gap: 5px; flex-wrap: wrap; }
.chip { padding: 4px 12px; border-radius: 14px; border: 1px solid #ffe0d6; background: #fff; cursor: pointer; font-size: 12px; transition: 160ms; color: #636e72; }
.chip:hover { border-color: #e17055; color: #e17055; }
.chip.active { background: linear-gradient(135deg, #e17055, #fd79a8); color: #fff; border-color: transparent; }

.product-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(190px, 1fr)); gap: 12px; }
.product-card { border-radius: 14px; background: #fff; border: 1px solid rgba(225,112,85,0.08); overflow: hidden; transition: all 200ms; }
.product-card:hover { box-shadow: 0 8px 28px rgba(225,112,85,0.12); transform: translateY(-3px); }

.product-image { height: 170px; display: flex; align-items: center; justify-content: center; background: linear-gradient(135deg, #ffecd2, #fcb69f); position: relative; overflow: hidden; }
.product-img { width: 100%; height: 100%; object-fit: cover; transition: transform 300ms; }
.product-card:hover .product-img { transform: scale(1.06); }
.product-tags { position: absolute; top: 8px; left: 8px; display: flex; gap: 4px; }
.product-tag { padding: 2px 8px; border-radius: 6px; background: linear-gradient(135deg, #e17055, #d63031); color: #fff; font-size: 10px; font-weight: 600; }
.product-role-badge { position: absolute; bottom: 8px; right: 8px; padding: 3px 10px; border-radius: 12px; background: linear-gradient(135deg, #6c5ce7, #a29bfe); color: #fff; font-size: 10px; font-weight: 600; backdrop-filter: blur(4px); }

.product-info { padding: 10px 12px; }
.product-name { margin: 0 0 5px; font-size: 13px; line-height: 1.4; }
.product-meta { display: flex; gap: 8px; font-size: 11px; color: #999; margin-bottom: 6px; }
.product-rating { color: #fdcb6e; }
.product-price-row { display: flex; align-items: baseline; gap: 5px; margin-bottom: 8px; }
.product-price { font-size: 17px; font-weight: 700; color: #d63031; }
.product-original-price { font-size: 11px; color: #ccc; text-decoration: line-through; }
.product-discount { font-size: 10px; padding: 2px 6px; border-radius: 4px; background: linear-gradient(135deg, #ffeaa7, #fdcb6e); color: #d63031; font-weight: 700; }

.product-actions { display: flex; gap: 5px; }
.btn-cart { flex: 1; padding: 6px 0; border-radius: 8px; border: 1px solid rgba(225,112,85,0.3); background: rgba(225,112,85,0.05); color: #e17055; cursor: pointer; font-size: 11px; font-weight: 600; display: flex; align-items: center; justify-content: center; gap: 3px; transition: 160ms; }
.btn-cart:hover { background: rgba(225,112,85,0.12); }
.btn-buy { flex: 1; padding: 6px 0; border-radius: 8px; border: none; background: linear-gradient(135deg, #e17055, #fd79a8); color: #fff; cursor: pointer; font-size: 11px; font-weight: 600; transition: opacity 160ms; }
.btn-buy:hover { opacity: 0.9; }

.empty-store { text-align: center; padding: 50px 0; background: #fff; border-radius: 14px; }
.empty-store p { color: #999; margin-top: 12px; }
.back-btn { margin-top: 12px; padding: 8px 20px; border-radius: 20px; border: none; background: linear-gradient(135deg, #e17055, #fd79a8); color: #fff; cursor: pointer; font-size: 13px; font-weight: 600; }

/* 限时秒杀 */
.flash-section { background: linear-gradient(135deg, #fff5f5, #ffeaa7, #fff); border-radius: 14px; padding: 14px 16px; margin-bottom: 14px; border: 1px solid rgba(214,48,49,0.12); }
.flash-header { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; }
.flash-title { font-size: 15px; font-weight: 700; color: #d63031; }
.flash-countdown { font-size: 12px; color: #e17055; }
.flash-countdown strong { font-family: monospace; }
.flash-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
.flash-card { display: flex; align-items: center; gap: 10px; padding: 10px; border-radius: 10px; background: #fff; border: 1px solid rgba(0,0,0,0.04); }
.flash-visual { width: 48px; height: 48px; border-radius: 10px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.flash-discount-badge { padding: 3px 7px; border-radius: 6px; background: rgba(255,255,255,0.9); color: #d63031; font-size: 10px; font-weight: 800; }
.flash-info { flex: 1; min-width: 0; }
.flash-info h5 { margin: 0 0 3px; font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.flash-price-row { display: flex; align-items: baseline; gap: 4px; }
.flash-price { font-size: 15px; font-weight: 700; color: #d63031; }
.flash-original { font-size: 10px; color: #ccc; text-decoration: line-through; }
.flash-btn { padding: 5px 10px; border-radius: 6px; border: none; background: linear-gradient(135deg, #d63031, #e17055); color: #fff; cursor: pointer; font-size: 11px; font-weight: 600; white-space: nowrap; }

/* 推荐栏 */
.store-rec { margin-bottom: 14px; }
.store-rec-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 10px; }
.store-rec-tabs { display: flex; gap: 6px; }
.store-rec-tab { padding: 5px 14px; border-radius: 16px; border: 1px solid #ffe0d6; background: #fff; cursor: pointer; font-size: 12px; font-weight: 600; transition: 160ms; color: #636e72; }
.store-rec-tab:hover { border-color: #e17055; color: #e17055; }
.store-rec-tab.active { background: linear-gradient(135deg, #e17055, #fd79a8); color: #fff; border-color: transparent; }
.store-rec-nav { display: flex; gap: 4px; }
.store-rec-arrow { width: 26px; height: 26px; border-radius: 50%; border: 1px solid #ffe0d6; background: #fff; cursor: pointer; display: flex; align-items: center; justify-content: center; }
.store-rec-scroll { display: flex; gap: 10px; overflow-x: auto; scroll-behavior: smooth; padding: 4px 0 8px; scrollbar-width: none; }
.store-rec-scroll::-webkit-scrollbar { display: none; }
.store-rec-card { flex: 0 0 150px; border-radius: 12px; background: #fff; border: 1px solid rgba(225,112,85,0.08); overflow: hidden; cursor: pointer; transition: 200ms; }
.store-rec-card:hover { box-shadow: 0 4px 16px rgba(225,112,85,0.12); transform: translateY(-2px); }
.store-rec-image { height: 72px; display: flex; align-items: center; justify-content: center; background: linear-gradient(135deg, #ffeaa7, #ffecd2); position: relative; }
.store-rec-emoji { font-size: 32px; }
.store-rec-tag { position: absolute; top: 4px; left: 4px; padding: 2px 6px; border-radius: 4px; background: rgba(225,112,85,0.15); color: #e17055; font-size: 9px; font-weight: 600; }
.store-rec-info { padding: 7px 9px; }
.store-rec-info h5 { margin: 0 0 3px; font-size: 11px; line-height: 1.3; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.store-rec-price { display: flex; align-items: baseline; gap: 4px; }
.store-rec-current { font-size: 14px; font-weight: 700; color: #d63031; }
.store-rec-old { font-size: 10px; color: #ccc; text-decoration: line-through; }

/* 右侧聊天面板 */
.chat-panel { position: sticky; top: 0; height: fit-content; max-height: calc(100vh - 80px); background: #fff; border-radius: 14px; border: 1px solid rgba(108,92,231,0.12); overflow: hidden; display: flex; flex-direction: column; }
.chat-panel.collapsed { max-height: unset; }
.chat-header { display: flex; align-items: center; justify-content: space-between; padding: 12px 14px; background: linear-gradient(135deg, #6c5ce7, #a29bfe); color: #fff; cursor: pointer; }
.chat-title { display: flex; align-items: center; gap: 8px; font-size: 13px; font-weight: 600; }
.chat-dot { width: 8px; height: 8px; border-radius: 50%; background: #55efc4; animation: pulse 2s infinite; }
@keyframes pulse { 0%, 100% { opacity: 1; } 50% { opacity: 0.4; } }
.chat-toggle { background: none; border: none; color: #fff; font-size: 18px; cursor: pointer; }
.chat-body { display: flex; flex-direction: column; flex: 1; min-height: 380px; }
.chat-messages { flex: 1; padding: 12px; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; max-height: 340px; }
.chat-msg { display: flex; }
.chat-msg.bot { justify-content: flex-start; }
.chat-msg.user { justify-content: flex-end; }
.chat-bubble { max-width: 85%; padding: 9px 13px; border-radius: 14px; font-size: 12px; line-height: 1.5; }
.chat-msg.bot .chat-bubble { background: #f0f0f7; color: #2d3436; border-bottom-left-radius: 4px; }
.chat-msg.user .chat-bubble { background: linear-gradient(135deg, #6c5ce7, #a29bfe); color: #fff; border-bottom-right-radius: 4px; }
.chat-input-area { display: flex; gap: 6px; padding: 10px 12px; border-top: 1px solid #f0f0f0; }
.chat-input-area input { flex: 1; padding: 8px 12px; border-radius: 18px; border: 1px solid #e8e8ec; font-size: 12px; outline: none; }
.chat-input-area input:focus { border-color: #a29bfe; }
.chat-send { padding: 7px 14px; border-radius: 18px; border: none; background: linear-gradient(135deg, #6c5ce7, #a29bfe); color: #fff; cursor: pointer; font-size: 12px; font-weight: 600; }
.chat-send:disabled { opacity: 0.6; cursor: not-allowed; }

/* Coze AI 徽章 */
.coze-badge { padding: 2px 8px; border-radius: 10px; background: rgba(255,255,255,0.25); font-size: 10px; font-weight: 700; backdrop-filter: blur(4px); }

/* 快捷提问标签 */
.chat-quick-chips { display: flex; gap: 5px; padding: 8px 12px; flex-wrap: wrap; border-bottom: 1px solid #f0f0f0; }
.quick-chip { padding: 4px 10px; border-radius: 14px; border: 1px solid #e8e8ec; background: #f8f8fc; cursor: pointer; font-size: 11px; color: #6c5ce7; font-weight: 500; transition: 160ms; white-space: nowrap; }
.quick-chip:hover { background: #6c5ce7; color: #fff; border-color: #6c5ce7; }

/* 打字动画 */
.typing { display: flex; gap: 4px; align-items: center; padding: 12px 16px; }
.typing .dot { width: 7px; height: 7px; border-radius: 50%; background: #a29bfe; animation: typingBounce 1.4s infinite; }
.typing .dot:nth-child(2) { animation-delay: 0.2s; }
.typing .dot:nth-child(3) { animation-delay: 0.4s; }
@keyframes typingBounce { 0%, 60%, 100% { transform: translateY(0); opacity: 0.4; } 30% { transform: translateY(-6px); opacity: 1; } }

/* 底部提示 */
.chat-footer-hint { text-align: center; padding: 6px; font-size: 10px; color: #a29bfe; border-top: 1px solid #f0f0f0; }

@media (max-width: 768px) {
  .store-layout { grid-template-columns: 1fr; }
  .store-sidebar { position: static; }
  .chat-panel { display: none; }
  .product-grid { grid-template-columns: repeat(2, 1fr); }
  .flash-grid { grid-template-columns: 1fr; }
}
</style>
