<script setup>
import { ref, computed } from "vue";
import SvgIcon from "../components/SvgIcon.vue";

const cartItems = ref([
  { id: 1, name: "积雪草舒缓爽肤水 150ml", price: 89, quantity: 2, image: "skincare", selected: true },
  { id: 2, name: "玻尿酸精华液 30ml", price: 128, quantity: 1, image: "serum", selected: true },
  { id: 3, name: "维C亮白面膜 5片装", price: 59, quantity: 3, image: "mask", selected: true },
  { id: 5, name: "哑光口红 #01 正红色", price: 79, quantity: 1, image: "lipstick", selected: false },
  { id: 7, name: "SPF50防晒霜 60ml", price: 109, quantity: 2, image: "skincare", selected: true }
]);

const allSelected = computed(() => cartItems.value.length > 0 && cartItems.value.every(i => i.selected));
const selectedItems = computed(() => cartItems.value.filter(i => i.selected));
const selectedCount = computed(() => selectedItems.value.reduce((s, i) => s + i.quantity, 0));
const totalPrice = computed(() => selectedItems.value.reduce((s, i) => s + i.price * i.quantity, 0));

function toggleAll() {
  const val = !allSelected.value;
  cartItems.value.forEach(i => i.selected = val);
}
function updateQty(item, delta) {
  item.quantity = Math.max(1, item.quantity + delta);
}
function removeItem(id) {
  cartItems.value = cartItems.value.filter(i => i.id !== id);
}
function handleCheckout() {
  if (selectedCount.value === 0) return;
  alert(`订单已提交！共${selectedCount.value}件商品，总计¥${totalPrice.value}`);
  cartItems.value = cartItems.value.filter(i => !i.selected);
}

const productColors = {
  skincare: { bg: "#e0f2fe", fg: "#3b82f6" },
  serum: { bg: "#f0fdf4", fg: "#22c55e" },
  mask: { bg: "#fef3c7", fg: "#f59e0b" },
  lipstick: { bg: "#fce7f3", fg: "#ec4899" },
  bodycare: { bg: "#f0fdfa", fg: "#14b8a6" },
  fragrance: { bg: "#fdf2f8", fg: "#d946ef" }
};
</script>

<template>
  <div class="cart-page">
    <div class="page-title">
      <SvgIcon name="cart" size="22" color="#14786c" />
      <h2>我的购物车</h2>
      <span class="count-badge">{{ cartItems.length }}件商品</span>
    </div>

    <div v-if="cartItems.length === 0" class="empty-cart">
      <SvgIcon name="cart" size="48" color="#ddd" />
      <p>购物车是空的</p>
      <RouterLink to="/store/home" class="go-shop-btn">去逛逛</RouterLink>
    </div>

    <template v-else>
      <!-- 购物车列表 -->
      <div class="cart-list">
        <!-- 表头 -->
        <div class="cart-header-row">
          <label class="check-all">
            <input type="checkbox" :checked="allSelected" @change="toggleAll" />
            <span>全选</span>
          </label>
          <span class="col-product">商品信息</span>
          <span class="col-price">单价</span>
          <span class="col-qty">数量</span>
          <span class="col-subtotal">小计</span>
          <span class="col-action">操作</span>
        </div>

        <!-- 商品行 -->
        <div v-for="item in cartItems" :key="item.id" class="cart-row">
          <label class="row-check">
            <input type="checkbox" v-model="item.selected" />
          </label>
          <div class="col-product">
            <div class="product-thumb" :style="{ background: productColors[item.image]?.bg || '#f0f0f0' }">
              <SvgIcon name="package" size="20" :color="productColors[item.image]?.fg || '#999'" />
            </div>
            <span class="product-name">{{ item.name }}</span>
          </div>
          <span class="col-price">¥{{ item.price }}</span>
          <div class="col-qty">
            <div class="qty-control">
              <button @click="updateQty(item, -1)">-</button>
              <span>{{ item.quantity }}</span>
              <button @click="updateQty(item, 1)">+</button>
            </div>
          </div>
          <span class="col-subtotal">¥{{ item.price * item.quantity }}</span>
          <div class="col-action">
            <button class="remove-btn" @click="removeItem(item.id)">
              <SvgIcon name="trash" size="14" color="#999" />
            </button>
          </div>
        </div>
      </div>

      <!-- 底部结算栏 -->
      <div class="cart-footer">
        <label class="check-all">
          <input type="checkbox" :checked="allSelected" @change="toggleAll" />
          <span>全选</span>
        </label>
        <button class="batch-remove" @click="cartItems = cartItems.filter(i => !i.selected)">
          <SvgIcon name="trash" size="14" /> 删除选中
        </button>
        <div class="footer-right">
          <div class="total-info">
            <span>已选 <strong>{{ selectedCount }}</strong> 件</span>
            <span class="total-price">合计：<strong>¥{{ totalPrice }}</strong></span>
          </div>
          <button class="checkout-btn" :disabled="selectedCount === 0" @click="handleCheckout">
            去结算
          </button>
        </div>
      </div>
    </template>
  </div>
</template>

<style scoped>
.cart-page { display: flex; flex-direction: column; gap: 16px; }
.page-title { display: flex; align-items: center; gap: 8px; }
.page-title h2 { margin: 0; font-size: 20px; }
.count-badge { font-size: 12px; color: #999; background: #f0f0f0; padding: 2px 10px; border-radius: 12px; }

.empty-cart { text-align: center; padding: 60px 0; background: #fff; border-radius: 14px; }
.empty-cart p { color: #999; margin: 12px 0 20px; }
.go-shop-btn { display: inline-block; padding: 10px 28px; border-radius: 10px; background: linear-gradient(135deg, #14786c, #17a698); color: #fff; text-decoration: none; font-weight: 600; }

.cart-list { background: #fff; border-radius: 14px; overflow: hidden; }
.cart-header-row { display: grid; grid-template-columns: 50px 1fr 80px 120px 80px 60px; align-items: center; padding: 12px 16px; background: #fafafa; font-size: 12px; color: #999; border-bottom: 1px solid #eee; }
.cart-row { display: grid; grid-template-columns: 50px 1fr 80px 120px 80px 60px; align-items: center; padding: 16px; border-bottom: 1px solid #f5f5f5; transition: background 160ms; }
.cart-row:hover { background: #fafbfc; }

.check-all { display: flex; align-items: center; gap: 6px; font-size: 13px; cursor: pointer; }
.check-all input { accent-color: #14786c; width: 16px; height: 16px; }
.row-check input { accent-color: #14786c; width: 16px; height: 16px; }

.col-product { display: flex; align-items: center; gap: 12px; }
.product-thumb { width: 56px; height: 56px; border-radius: 8px; display: flex; align-items: center; justify-content: center; flex-shrink: 0; }
.product-name { font-size: 13px; line-height: 1.4; }
.col-price { font-size: 14px; color: #666; }
.col-subtotal { font-size: 14px; color: #c45757; font-weight: 600; }

.qty-control { display: flex; align-items: center; border: 1px solid #eee; border-radius: 6px; overflow: hidden; width: fit-content; }
.qty-control button { width: 28px; height: 28px; border: none; background: #f5f5f5; cursor: pointer; font-size: 14px; display: flex; align-items: center; justify-content: center; }
.qty-control button:hover { background: #eee; }
.qty-control span { width: 36px; text-align: center; font-size: 13px; font-weight: 600; }

.remove-btn { border: none; background: transparent; cursor: pointer; padding: 6px; border-radius: 6px; transition: 160ms; }
.remove-btn:hover { background: rgba(196,87,87,0.08); color: #c45757; }

.cart-footer { display: flex; align-items: center; gap: 16px; padding: 14px 16px; background: #fff; border-radius: 14px; position: sticky; bottom: 0; box-shadow: 0 -2px 8px rgba(0,0,0,0.04); }
.batch-remove { display: flex; align-items: center; gap: 4px; padding: 6px 12px; border: 1px solid #eee; border-radius: 6px; background: #fff; color: #999; cursor: pointer; font-size: 12px; transition: 160ms; }
.batch-remove:hover { color: #c45757; border-color: rgba(196,87,87,0.3); }
.footer-right { margin-left: auto; display: flex; align-items: center; gap: 16px; }
.total-info { font-size: 13px; color: #666; }
.total-info strong { color: #14786c; }
.total-price strong { font-size: 20px; color: #c45757; }
.checkout-btn { padding: 10px 32px; border-radius: 10px; border: none; background: linear-gradient(135deg, #14786c, #17a698); color: #fff; font-size: 15px; font-weight: 600; cursor: pointer; transition: 160ms; }
.checkout-btn:hover { opacity: 0.9; }
.checkout-btn:disabled { opacity: 0.4; cursor: not-allowed; }

@media (max-width: 768px) {
  .cart-header-row { display: none; }
  .cart-row { grid-template-columns: 40px 1fr; gap: 8px; }
  .col-price, .col-subtotal, .col-action { grid-column: 2; }
  .col-qty { grid-column: 2; }
}
</style>
