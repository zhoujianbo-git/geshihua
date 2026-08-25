<script setup>
import { reactive, provide, ref } from "vue";
import { useRouter } from "vue-router";
import AppLayout from "./layouts/AppLayout.vue";
import ClientLayout from "./layouts/ClientLayout.vue";
import LoginPage from "./pages/LoginPage.vue";
import PortalPage from "./pages/PortalPage.vue";

const router = useRouter();

const session = reactive({
  isLoggedIn: false,
  name: "林玥",
  role: "管理员"
});

const showLoginModal = ref(false);

provide("session", session);

function handleRequireLogin() {
  showLoginModal.value = true;
}

function handleLogin(payload) {
  session.isLoggedIn = true;
  session.name = payload.username || "林玥";
  session.role = payload.role || "管理员";
  showLoginModal.value = false;
  const target = session.role === "客户" ? "/store/home" : "/dashboard";
  router.replace(target);
}

function handleLogout() {
  session.isLoggedIn = false;
  session.name = "林玥";
  session.role = "管理员";
  showLoginModal.value = false;
  router.replace("/");
}

function handleRoleChange(role) {
  session.role = role;
  const target = role === "客户" ? "/store/home" : "/dashboard";
  router.replace(target);
}

function handleCloseLogin() {
  showLoginModal.value = false;
}
</script>

<template>
  <!-- 未登录：登录页面 -->
  <LoginPage v-if="!session.isLoggedIn" @login="handleLogin" />

  <!-- 已登录 + 客户角色：客户端布局 -->
  <ClientLayout
    v-else-if="session.role === '客户'"
    :session="session"
    @logout="handleLogout"
  />

  <!-- 已登录 + 内部角色：后台管理布局 -->
  <AppLayout
    v-else
    :session="session"
    @logout="handleLogout"
    @role-change="handleRoleChange"
  />

  <!-- 登录弹窗（角色切换时弹出） -->
  <Teleport to="body">
    <div v-if="showLoginModal" class="login-overlay">
      <div class="login-overlay-bg" @click="handleCloseLogin" />
      <div class="login-overlay-content">
        <button class="login-close" @click="handleCloseLogin">
          <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="18" y1="6" x2="6" y2="18"/><line x1="6" y1="6" x2="18" y2="18"/></svg>
        </button>
        <LoginPage @login="handleLogin" />
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.login-overlay {
  position: fixed;
  inset: 0;
  z-index: 9999;
  display: flex;
  align-items: center;
  justify-content: center;
}
.login-overlay-bg {
  position: absolute;
  inset: 0;
  background: rgba(0, 0, 0, 0.5);
  backdrop-filter: blur(4px);
}
.login-overlay-content {
  position: relative;
  z-index: 1;
  width: 90vw;
  max-width: 900px;
  max-height: 90vh;
  overflow-y: auto;
  border-radius: 20px;
}
.login-close {
  position: absolute;
  top: 12px;
  right: 12px;
  z-index: 10;
  width: 36px;
  height: 36px;
  border-radius: 50%;
  border: none;
  background: rgba(255,255,255,0.15);
  color: #fff;
  cursor: pointer;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: background 160ms;
}
.login-close:hover {
  background: rgba(255,255,255,0.25);
}
</style>
