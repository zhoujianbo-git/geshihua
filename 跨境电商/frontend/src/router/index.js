import { createRouter, createWebHistory } from "vue-router";
import DashboardPage from "../pages/DashboardPage.vue";
import ChatPage from "../pages/ChatPage.vue";
import TasksPage from "../pages/TasksPage.vue";
import OperationsPage from "../pages/OperationsPage.vue";
import ProcurementPage from "../pages/ProcurementPage.vue";
import LogisticsPage from "../pages/LogisticsPage.vue";
import FinancePage from "../pages/FinancePage.vue";
import ServicePage from "../pages/ServicePage.vue";
import KnowledgePage from "../pages/KnowledgePage.vue";
import ApprovalsPage from "../pages/ApprovalsPage.vue";
import AdminPage from "../pages/AdminPage.vue";
import StorePage from "../pages/StorePage.vue";
import ProductWorkflow from "../pages/ProductWorkflow.vue";
import MerchantPage from "../pages/MerchantPage.vue";

// 占位组件（客户端路由由 ClientLayout 内部切换，不需要 router-view 渲染）
const ClientPlaceholder = { template: "<div />" };

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: "/", redirect: "/dashboard" },
    { path: "/dashboard", component: DashboardPage },
    { path: "/chat", component: ChatPage },
    { path: "/tasks", component: TasksPage },
    { path: "/operations", component: OperationsPage },
    { path: "/procurement", component: ProcurementPage },
    { path: "/logistics", component: LogisticsPage },
    { path: "/finance", component: FinancePage },
    { path: "/service", component: ServicePage },
    { path: "/knowledge", component: KnowledgePage },
    { path: "/approvals", component: ApprovalsPage },
    { path: "/admin", component: AdminPage },
    { path: "/workflow", component: ProductWorkflow },
    { path: "/merchant", component: MerchantPage },
    // 客户端路由（由 ClientLayout 的 computed component 切换页面）
    { path: "/store", redirect: "/store/home" },
    { path: "/store/home", component: ClientPlaceholder },
    { path: "/store/cart", component: ClientPlaceholder },
    { path: "/store/orders", component: ClientPlaceholder },
    { path: "/store/profile", component: ClientPlaceholder },
    { path: "/store/messages", component: ClientPlaceholder },
    { path: "/:pathMatch(.*)*", redirect: "/dashboard" }
  ]
});

export default router;
