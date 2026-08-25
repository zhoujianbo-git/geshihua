import { createRouter, createWebHistory } from "vue-router";

// 客户端路由由 ClientLayout 内部 component :is 切换，使用占位组件
const ClientPlaceholder = { template: "<div />" };

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", redirect: "/store/home" },
    { path: "/store", redirect: "/store/home" },
    { path: "/store/home", component: ClientPlaceholder },
    { path: "/store/cart", component: ClientPlaceholder },
    { path: "/store/orders", component: ClientPlaceholder },
    { path: "/store/profile", component: ClientPlaceholder },
    { path: "/store/messages", component: ClientPlaceholder },
    { path: "/login", name: "login", component: ClientPlaceholder },
    { path: "/:pathMatch(.*)*", redirect: "/store/home" }
  ]
});

export default router;
