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

// ── 商品数据 ──
const searchKeyword = ref("");
const products = ref([
  { id: 1, name: "积雪草舒缓爽肤水 150ml", category: "护肤品", price: 89, original_price: 119, rating: 4.8, sales: 2340, stock: 120, image: "🧴", tags: ["热销", "敏感肌"] },
  { id: 2, name: "玻尿酸精华液 30ml", category: "精华液", price: 128, original_price: 168, rating: 4.9, sales: 1856, stock: 850, image: "💧", tags: ["新品"] },
  { id: 3, name: "维C亮白面膜 5片装", category: "面膜", price: 59, original_price: 79, rating: 4.7, sales: 5621, stock: 200, image: "✨", tags: ["热销", "爆款"] },
  { id: 4, name: "视黄醇抗皱面霜 50ml", category: "护肤品", price: 198, original_price: 258, rating: 4.6, sales: 890, stock: 430, image: "🧴", tags: ["抗老"] },
  { id: 5, name: "哑光口红 #01 正红色", category: "彩妆", price: 79, original_price: 99, rating: 4.8, sales: 3200, stock: 65, image: "💄", tags: ["热销"] },
  { id: 6, name: "12色大地眼影盘", category: "彩妆", price: 149, original_price: 189, rating: 4.5, sales: 1230, stock: 380, image: "🎨", tags: [] },
  { id: 7, name: "SPF50防晒霜 60ml", category: "护肤品", price: 109, original_price: 139, rating: 4.9, sales: 4560, stock: 1200, image: "☀️", tags: ["夏季必备"] },
  { id: 8, name: "乳木果身体乳 250ml", category: "身体护理", price: 69, original_price: 89, rating: 4.7, sales: 1890, stock: 90, image: "🧴", tags: [] },
  { id: 9, name: "玫瑰护手霜 75ml", category: "身体护理", price: 39, original_price: 49, rating: 4.6, sales: 3450, stock: 560, image: "🌹", tags: ["好评如潮"] },
  { id: 10, name: "烟酰胺美白精华 30ml", category: "精华液", price: 158, original_price: 198, rating: 4.8, sales: 2100, stock: 50, image: "💧", tags: ["美白", "库存紧张"] },
  { id: 11, name: "花香调香水 50ml", category: "香氛", price: 268, original_price: 328, rating: 4.5, sales: 780, stock: 220, image: "🌸", tags: [] },
  { id: 12, name: "A款礼盒套装", category: "套装", price: 399, original_price: 499, rating: 4.9, sales: 456, stock: 180, image: "🎁", tags: ["送礼首选"] }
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

function addToCart(product) {
  alert(`已将“${product.name}”加入购物车`);
}
function buyNow(product) {
  alert(`立即购买：${product.name}，¥${product.price}`);
}

// 推荐滑动栏
const recSections = [
  { key: "guess", title: "猜你喜欢", icon: "✨", items: [
    { id: 501, name: "玻尿酸精华液 30ml", price: 128, original_price: 168, rating: 4.9, emoji: "💧", tag: "智能推荐" },
    { id: 502, name: "积雪草舒缓爽肤水 150ml", price: 89, original_price: 119, rating: 4.8, emoji: "🧴", tag: "为您精选" },
    { id: 503, name: "维C亮白面膜 5片装", price: 59, original_price: 79, rating: 4.7, emoji: "✨", tag: "热销" },
    { id: 504, name: "SPF50防晒霜 60ml", price: 109, original_price: 139, rating: 4.9, emoji: "☀️", tag: "夏季必备" },
    { id: 505, name: "烟酰胺美白精华 30ml", price: 158, original_price: 198, rating: 4.8, emoji: "💧", tag: "美白" }
  ]},
  { key: "hot", title: "热销排行", icon: "🔥", items: [
    { id: 601, name: "维C亮白面膜 5片装", price: 59, original_price: 79, rating: 4.7, emoji: "✨", tag: "销量TOP1" },
    { id: 602, name: "SPF50防晒霜 60ml", price: 109, original_price: 139, rating: 4.9, emoji: "☀️", tag: "TOP2" },
    { id: 603, name: "玫瑰护手霜 75ml", price: 39, original_price: 49, rating: 4.6, emoji: "🌹", tag: "TOP3" },
    { id: 604, name: "哑光口红 #01", price: 79, original_price: 99, rating: 4.8, emoji: "💄", tag: "TOP4" },
    { id: 605, name: "积雪草舒缓爽肤水", price: 89, original_price: 119, rating: 4.8, emoji: "🧴", tag: "TOP5" }
  ]}
];
const activeRec = ref("guess");
const activeRecSection = computed(() => recSections.find(s => s.key === activeRec.value));
const recScrollRef = ref(null);
function scrollRec(dir) {
  recScrollRef.value?.scrollBy({ left: dir * 220, behavior: "smooth" });
}

// 模拟限时秒杀
const flashDeals = [
  { name: "乳木果身体乳", price: 49, original: 89, discount: "45%OFF", endIn: "02:15:33", emoji: "🧴" },
  { name: "玫瑰护手霜", price: 29, original: 49, discount: "41%OFF", endIn: "02:15:33", emoji: "🌹" },
  { name: "维C亮白面膜", price: 39, original: 79, discount: "51%OFF", endIn: "05:30:12", emoji: "✨" }
];
</script>

<template>
  <div class="store-page">
    <div class="store-layout">
      <!-- 左侧分类侧边栏 -->
      <aside class="store-sidebar">
        <div class="sidebar-title">
          <SvgIcon name="grid" size="16" color="#14786c" />
          <span>全部分类</span>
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

            <!-- hover子分类面板 -->
            <div v-if="hoveredCategory === cat" class="sub-panel">
              <div class="sub-panel-header">{{ cat.name }}</div>
              <div class="sub-tags">
                <button
                  v-for="sub in cat.subs" :key="sub"
                  class="sub-tag"
                  :class="{ active: selectedCategory === sub }"
                  @click.stop="selectSub(sub)"
                >{{ sub }}</button>
              </div>
            </div>
          </div>
        </div>
      </aside>

      <!-- 右侧商品区 -->
      <main class="store-main">
        <!-- 限时秒杀 -->
        <section class="flash-section">
          <div class="flash-header">
            <span class="flash-title">⚡ 限时秒杀</span>
            <span class="flash-countdown">距离结束还剩 <strong>{{ flashDeals[0].endIn }}</strong></span>
          </div>
          <div class="flash-grid">
            <div v-for="deal in flashDeals" :key="deal.name" class="flash-card">
              <span class="flash-emoji">{{ deal.emoji }}</span>
              <div class="flash-info">
                <h5>{{ deal.name }}</h5>
                <div class="flash-price-row">
                  <span class="flash-price">¥{{ deal.price }}</span>
                  <span class="flash-original">¥{{ deal.original }}</span>
                  <span class="flash-discount">{{ deal.discount }}</span>
                </div>
              </div>
              <button class="flash-btn" @click="alert('秒杀：' + deal.name)">立即抢购</button>
            </div>
          </div>
        </section>

        <!-- 推荐滑动栏 -->
        <section class="store-rec">
          <div class="store-rec-header">
            <div class="store-rec-tabs">
              <button v-for="s in recSections" :key="s.key" class="store-rec-tab" :class="{ active: activeRec === s.key }" @click="activeRec = s.key">
                {{ s.icon }} {{ s.title }}
              </button>
            </div>
            <div class="store-rec-nav">
              <button class="store-rec-arrow" @click="scrollRec(-1)">
                <SvgIcon name="chevronLeft" size="16" />
              </button>
              <button class="store-rec-arrow" @click="scrollRec(1)">
                <SvgIcon name="chevronRight" size="16" />
              </button>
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
              <span class="product-emoji">{{ p.image }}</span>
              <div v-if="p.tags.length" class="product-tags">
                <span v-for="tag in p.tags" :key="tag" class="product-tag">{{ tag }}</span>
              </div>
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
                <button class="btn-cart" @click="addToCart(p)">
                  <SvgIcon name="cart" size="13" /> 加入购物车
                </button>
                <button class="btn-buy" @click="buyNow(p)">立即购买</button>
              </div>
            </div>
          </div>
        </div>

        <div v-if="filteredProducts.length === 0" class="empty-store">
          <SvgIcon name="package" size="40" color="#ddd" />
          <p>没有找到匹配的商品</p>
        </div>
      </main>
    </div>
  </div>
</template>

<style scoped>
.store-page { }
.store-layout { display: grid; grid-template-columns: 220px 1fr; gap: 20px; }

/* 左侧分类侧边栏 */
.store-sidebar { background: #fff; border-radius: 14px; padding: 12px; height: fit-content; position: sticky; top: 76px; }
.sidebar-title { display: flex; align-items: center; gap: 6px; padding: 8px 12px; font-size: 14px; font-weight: 700; color: #333; margin-bottom: 4px; }

.cat-list { display: flex; flex-direction: column; gap: 2px; }
.cat-item { display: flex; align-items: center; gap: 8px; padding: 10px 12px; border-radius: 8px; cursor: pointer; font-size: 13px; color: #555; transition: 160ms; position: relative; }
.cat-item:hover { background: #f8f9fa; color: #333; }
.cat-item.active { background: rgba(20,120,108,0.08); color: #14786c; font-weight: 600; }
.cat-item.active svg:first-child { stroke: #14786c; }
.cat-item span { flex: 1; }

/* 子分类面板 */
.sub-panel { position: absolute; left: 100%; top: -4px; margin-left: 8px; background: #fff; border-radius: 12px; box-shadow: 0 8px 24px rgba(0,0,0,0.12); padding: 16px; min-width: 280px; z-index: 50; border: 1px solid #eee; }
.sub-panel-header { font-size: 14px; font-weight: 700; color: #333; margin-bottom: 12px; padding-bottom: 8px; border-bottom: 1px solid #f0f0f0; }
.sub-tags { display: flex; flex-wrap: wrap; gap: 8px; }
.sub-tag { padding: 6px 14px; border-radius: 16px; border: 1px solid #eee; background: #f8f9fa; cursor: pointer; font-size: 12px; color: #666; transition: 160ms; }
.sub-tag:hover { border-color: #14786c; color: #14786c; }
.sub-tag.active { background: #14786c; color: #fff; border-color: transparent; }

/* 右侧商品区 */
.store-main { }
.store-toolbar { display: flex; flex-direction: column; gap: 10px; margin-bottom: 16px; }
.search-box { display: flex; align-items: center; gap: 8px; padding: 10px 14px; border-radius: 10px; border: 1px solid #eee; background: #fff; }
.search-box input { border: none; outline: none; flex: 1; font-size: 13px; background: transparent; }
.filter-chips { display: flex; gap: 6px; flex-wrap: wrap; }
.chip { padding: 5px 14px; border-radius: 16px; border: 1px solid #eee; background: #fff; cursor: pointer; font-size: 12px; transition: 160ms; color: #666; }
.chip:hover { border-color: #14786c; color: #14786c; }
.chip.active { background: #14786c; color: #fff; border-color: transparent; }

.product-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(210px, 1fr)); gap: 14px; }
.product-card { border-radius: 14px; background: #fff; border: 1px solid rgba(0,0,0,0.04); overflow: hidden; transition: all 200ms; }
.product-card:hover { box-shadow: 0 8px 24px rgba(0,0,0,0.08); transform: translateY(-2px); }

.product-image { height: 120px; display: flex; align-items: center; justify-content: center; background: linear-gradient(135deg, rgba(20,120,108,0.03), rgba(217,168,108,0.03)); position: relative; }
.product-emoji { font-size: 48px; }
.product-tags { position: absolute; top: 8px; left: 8px; display: flex; gap: 4px; }
.product-tag { padding: 2px 8px; border-radius: 6px; background: rgba(196,87,87,0.1); color: #c45757; font-size: 10px; font-weight: 600; }

.product-info { padding: 12px 14px; }
.product-name { margin: 0 0 6px; font-size: 13px; line-height: 1.4; }
.product-meta { display: flex; gap: 10px; font-size: 12px; color: #999; margin-bottom: 8px; }
.product-rating { color: #d9a86c; }

.product-price-row { display: flex; align-items: baseline; gap: 6px; margin-bottom: 10px; }
.product-price { font-size: 18px; font-weight: 700; color: #c45757; }
.product-original-price { font-size: 12px; color: #ccc; text-decoration: line-through; }
.product-discount { font-size: 10px; padding: 2px 6px; border-radius: 4px; background: rgba(196,87,87,0.1); color: #c45757; font-weight: 600; }

.product-actions { display: flex; gap: 6px; }
.btn-cart { flex: 1; padding: 7px 0; border-radius: 8px; border: 1px solid rgba(20,120,108,0.3); background: rgba(20,120,108,0.06); color: #14786c; cursor: pointer; font-size: 12px; font-weight: 600; display: flex; align-items: center; justify-content: center; gap: 4px; transition: 160ms; }
.btn-cart:hover { background: rgba(20,120,108,0.12); }
.btn-buy { flex: 1; padding: 7px 0; border-radius: 8px; border: none; background: linear-gradient(135deg, #14786c, #17a698); color: #fff; cursor: pointer; font-size: 12px; font-weight: 600; transition: opacity 160ms; }
.btn-buy:hover { opacity: 0.9; }

.empty-store { text-align: center; padding: 60px 0; background: #fff; border-radius: 14px; }
.empty-store p { color: #999; margin-top: 12px; }

/* 限时秒杀 */
.flash-section { background: linear-gradient(135deg, #fff5f5, #fff); border-radius: 14px; padding: 16px 20px; margin-bottom: 16px; border: 1px solid rgba(196,87,87,0.08); }
.flash-header { display: flex; align-items: center; gap: 12px; margin-bottom: 14px; }
.flash-title { font-size: 16px; font-weight: 700; }
.flash-countdown { font-size: 12px; color: #c45757; }
.flash-countdown strong { font-family: monospace; }
.flash-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; }
.flash-card { display: flex; align-items: center; gap: 10px; padding: 12px; border-radius: 10px; background: #fff; border: 1px solid rgba(0,0,0,0.04); }
.flash-emoji { font-size: 28px; flex-shrink: 0; }
.flash-info { flex: 1; min-width: 0; }
.flash-info h5 { margin: 0 0 4px; font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.flash-price-row { display: flex; align-items: baseline; gap: 4px; }
.flash-price { font-size: 16px; font-weight: 700; color: #c45757; }
.flash-original { font-size: 10px; color: #ccc; text-decoration: line-through; }
.flash-discount { font-size: 10px; padding: 1px 5px; border-radius: 3px; background: rgba(196,87,87,0.1); color: #c45757; font-weight: 600; }
.flash-btn { padding: 6px 12px; border-radius: 6px; border: none; background: linear-gradient(135deg, #c45757, #e07070); color: #fff; cursor: pointer; font-size: 11px; font-weight: 600; white-space: nowrap; transition: 160ms; }
.flash-btn:hover { opacity: 0.9; }

/* 推荐滑动栏 */
.store-rec { margin-bottom: 16px; }
.store-rec-header { display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px; }
.store-rec-tabs { display: flex; gap: 6px; }
.store-rec-tab { padding: 6px 16px; border-radius: 18px; border: 1px solid #eee; background: #fff; cursor: pointer; font-size: 13px; font-weight: 600; transition: 160ms; color: #666; }
.store-rec-tab:hover { border-color: #14786c; color: #14786c; }
.store-rec-tab.active { background: #14786c; color: #fff; border-color: transparent; }
.store-rec-nav { display: flex; gap: 4px; }
.store-rec-arrow { width: 28px; height: 28px; border-radius: 50%; border: 1px solid #eee; background: #fff; cursor: pointer; display: flex; align-items: center; justify-content: center; transition: 160ms; }
.store-rec-arrow:hover { background: #f5f5f5; }
.store-rec-scroll { display: flex; gap: 12px; overflow-x: auto; scroll-behavior: smooth; padding: 4px 0 8px; scrollbar-width: none; }
.store-rec-scroll::-webkit-scrollbar { display: none; }
.store-rec-card { flex: 0 0 160px; border-radius: 12px; background: #fff; border: 1px solid rgba(0,0,0,0.04); overflow: hidden; cursor: pointer; transition: 200ms; }
.store-rec-card:hover { box-shadow: 0 4px 16px rgba(0,0,0,0.08); transform: translateY(-2px); }
.store-rec-image { height: 80px; display: flex; align-items: center; justify-content: center; background: linear-gradient(135deg, rgba(20,120,108,0.03), rgba(217,168,108,0.03)); position: relative; }
.store-rec-emoji { font-size: 36px; }
.store-rec-tag { position: absolute; top: 4px; left: 4px; padding: 2px 6px; border-radius: 4px; background: rgba(20,120,108,0.1); color: #14786c; font-size: 10px; font-weight: 600; }
.store-rec-info { padding: 8px 10px; }
.store-rec-info h5 { margin: 0 0 4px; font-size: 12px; line-height: 1.3; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.store-rec-price { display: flex; align-items: baseline; gap: 4px; }
.store-rec-current { font-size: 15px; font-weight: 700; color: #c45757; }
.store-rec-old { font-size: 10px; color: #ccc; text-decoration: line-through; }

@media (max-width: 768px) {
  .store-layout { grid-template-columns: 1fr; }
  .store-sidebar { position: static; }
  .cat-list { flex-direction: row; overflow-x: auto; gap: 4px; }
  .cat-item { white-space: nowrap; }
  .sub-panel { display: none; }
  .product-grid { grid-template-columns: repeat(2, 1fr); gap: 10px; }
  .product-image { height: 90px; }
  .product-emoji { font-size: 36px; }
}
</style>
