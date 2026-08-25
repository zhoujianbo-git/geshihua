import { createRouter, createWebHistory } from "vue-router";
import DashboardPage from "../pages/DashboardPage.vue";
import ChatPage from "../pages/ChatPage.vue";
import TasksPage from "../pages/TasksPage.vue";
import OperationsPage from "../pages/OperationsPage.vue";
import ProcurementPage from "../pages/ProcurementBusinessPage.vue";
import LogisticsPage from "../pages/LogisticsPage.vue";
import FinancePage from "../pages/FinancePage.vue";
import ServicePage from "../pages/ServicePage.vue";
import KnowledgePage from "../pages/KnowledgePage.vue";
import ApprovalsPage from "../pages/ApprovalsPage.vue";
import AdminPage from "../pages/AdminPage.vue";
import ProductWorkflow from "../pages/ProductWorkflow.vue";
import MerchantPage from "../pages/MerchantPage.vue";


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
    { path: "/:pathMatch(.*)*", redirect: "/dashboard" }
  ]
});

export default router;
