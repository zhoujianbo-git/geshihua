<script setup>
import { reactive, provide, ref } from "vue";
import { useRouter } from "vue-router";
import AppLayout from "./layouts/AppLayout.vue";
import LoginPage from "./pages/LoginPage.vue";

const router = useRouter();

// 从 localStorage 恢复登录状态（刷新不丢失）
const savedToken = localStorage.getItem("token");
const savedUser = localStorage.getItem("userInfo");
let initLoggedIn = false;
let initName = "陈总";
let initRole = "管理员";
if (savedToken && savedUser) {
  try {
    const u = JSON.parse(savedUser);
    initLoggedIn = true;
    initName = u.display_name || u.username || "陈总";
    initRole = u.role || "管理员";
  } catch {}
}

const session = reactive({
  isLoggedIn: initLoggedIn,
  name: initName,
  role: initRole
});

provide("session", session);

function handleLogin(payload) {
  session.isLoggedIn = true;
  session.name = payload.username || "陈总";
  session.role = payload.role || "管理员";
  router.replace("/dashboard");
}

function handleLogout() {
  session.isLoggedIn = false;
  session.name = "陈总";
  session.role = "管理员";
  localStorage.removeItem("token");
  localStorage.removeItem("userInfo");
  router.replace("/");
}

function handleRoleChange(role) {
  session.role = role;
  router.replace("/dashboard");
}
</script>

<template>
  <!-- 未登录：登录页面 -->
  <LoginPage v-if="!session.isLoggedIn" @login="handleLogin" />

  <!-- 已登录：后台管理布局 -->
  <AppLayout
    v-else
    :session="session"
    @logout="handleLogout"
    @role-change="handleRoleChange"
  />
</template>

<style scoped>
/* Admin app has no special overlay styles, login is full page */
</style>
