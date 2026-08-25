import { computed, readonly, ref } from "vue";

import {
  ApiError,
  checkHealth,
  getAftersalePage,
  getAgents,
  getConsoleSettings,
  getOverview,
  getReconcilePage,
  getRiskPage,
  getSyncPage,
} from "@/api";
import type {
  AftersalePageData,
  AgentItem,
  ConsoleSettingsData,
  DashboardOverview,
  ReconcilePageData,
  RiskPageData,
  SyncPageData,
  SyncTask,
} from "@/types";

const overview = ref<DashboardOverview | null>(null);
const agents = ref<AgentItem[]>([]);
const syncTasks = ref<SyncTask[]>([]);
const syncPage = ref<SyncPageData | null>(null);
const reconcilePage = ref<ReconcilePageData | null>(null);
const aftersalePage = ref<AftersalePageData | null>(null);
const riskPage = ref<RiskPageData | null>(null);
const consoleSettings = ref<ConsoleSettingsData | null>(null);
const healthStatus = ref<"checking" | "online" | "offline">("checking");
const loading = ref(false);
const loadError = ref("");
let inFlight: Promise<void> | null = null;

async function refresh(): Promise<void> {
  if (inFlight) return inFlight;
  inFlight = (async () => {
    loading.value = true;
    loadError.value = "";
    healthStatus.value = "checking";
    try {
      const [
        health,
        nextOverview,
        nextAgents,
        nextSyncPage,
        nextReconcilePage,
        nextAftersalePage,
        nextRiskPage,
        nextSettings,
      ] = await Promise.all([
        checkHealth(),
        getOverview(),
        getAgents(),
        getSyncPage(),
        getReconcilePage(),
        getAftersalePage(),
        getRiskPage(),
        getConsoleSettings(),
      ]);
      healthStatus.value = health ? "online" : "offline";
      overview.value = nextOverview;
      agents.value = nextAgents;
      syncPage.value = nextSyncPage;
      reconcilePage.value = nextReconcilePage;
      aftersalePage.value = nextAftersalePage;
      riskPage.value = nextRiskPage;
      consoleSettings.value = nextSettings;
      syncTasks.value = [...nextSyncPage.items];
    } catch (error) {
      healthStatus.value = "offline";
      loadError.value = error instanceof ApiError ? error.message : "无法读取控制台数据";
    } finally {
      loading.value = false;
      inFlight = null;
    }
  })();
  return inFlight;
}

const differenceTasks = computed(() =>
  reconcilePage.value?.items ?? [],
);

const aftersaleTickets = computed(() => aftersalePage.value?.items ?? []);
const riskTasks = computed(() => riskPage.value?.items ?? []);
const sources = computed(() => syncPage.value?.sources ?? []);

export function useConsoleData() {
  return {
    overview: readonly(overview),
    agents: readonly(agents),
    syncTasks: readonly(syncTasks),
    syncPage: readonly(syncPage),
    reconcilePage: readonly(reconcilePage),
    aftersalePage: readonly(aftersalePage),
    riskPage: readonly(riskPage),
    consoleSettings: readonly(consoleSettings),
    differenceTasks,
    aftersaleTickets,
    riskTasks,
    sources,
    healthStatus: readonly(healthStatus),
    loading: readonly(loading),
    loadError: readonly(loadError),
    refresh,
  };
}
