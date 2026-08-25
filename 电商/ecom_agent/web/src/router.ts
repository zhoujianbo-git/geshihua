import { createRouter, createWebHashHistory } from "vue-router";

export const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    { path: "/", redirect: "/dashboard" },
    {
      path: "/dashboard",
      name: "dashboard",
      component: () => import("@/views/DashboardView.vue"),
    },
    {
      path: "/chat",
      name: "chat",
      component: () => import("@/views/ChatView.vue"),
    },
    {
      path: "/sync",
      name: "sync",
      component: () => import("@/views/SyncView.vue"),
    },
    {
      path: "/reconcile",
      name: "reconcile",
      component: () => import("@/views/ReconcileView.vue"),
    },
    {
      path: "/aftersale",
      name: "aftersale",
      component: () => import("@/views/AftersaleView.vue"),
    },
    {
      path: "/risk",
      name: "risk",
      component: () => import("@/views/RiskView.vue"),
    },
    {
      path: "/knowledge",
      name: "knowledge",
      component: () => import("@/views/KnowledgeView.vue"),
    },
    {
      path: "/settings",
      name: "settings",
      component: () => import("@/views/SettingsView.vue"),
    },
  ],
});
