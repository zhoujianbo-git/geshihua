<script setup>
import { ref } from "vue";
import { useRouter } from "vue-router";
import { login, register } from "../api/knowledge.js";

const router = useRouter();
const emit = defineEmits(["login"]);

const isRegister = ref(false);
const username = ref("");
const password = ref("");
const confirmPassword = ref("");
const displayName = ref("");
const loading = ref(false);
const errorMsg = ref("");
const successMsg = ref("");

async function handleSubmit() {
  loading.value = true;
  errorMsg.value = "";
  successMsg.value = "";

  try {
    if (isRegister.value) {
      if (password.value !== confirmPassword.value) {
        errorMsg.value = "两次输入的密码不一致";
        return;
      }
      if (!displayName.value.trim()) {
        errorMsg.value = "请输入显示名称";
        return;
      }
      await register(username.value, password.value, displayName.value);
      successMsg.value = "注册成功，请登录";
      isRegister.value = false;
      password.value = "";
      confirmPassword.value = "";
      displayName.value = "";
    } else {
      const result = await login(username.value, password.value);
      localStorage.setItem("token", result.token);
      localStorage.setItem("userInfo", JSON.stringify(result));
      emit("login", result);
      router.replace(result.role === "客户" ? "/store" : "/dashboard");
    }
  } catch (error) {
    const msg = error.message || "";
    if (msg.includes("服务器无响应") || msg.includes("ECONNREFUSED")) {
      errorMsg.value = "后端服务未启动，请先启动知识Agent服务（端口9000）";
    } else if (msg.includes("401") || msg.includes("未登录") || msg.includes("密码错误")) {
      errorMsg.value = "账号或密码错误，请重新输入";
    } else if (msg.includes("403")) {
      errorMsg.value = "账号已被禁用，请联系管理员";
    } else if (msg.includes("网络")) {
      errorMsg.value = "网络连接异常，请检查网络后重试";
    } else {
      errorMsg.value = msg || "登录失败，请稍后重试";
    }
  } finally {
    loading.value = false;
  }
}
</script>

<template>
  <div class="login-shell">
    <div class="login-bg" />
    <div class="login-card">
      <div class="login-copy">
        <div class="logo-mark">AG</div>
        <h1>美妆自营商城系统</h1>
        <p class="subtitle">Beauty Self-operated Mall System</p>
        <p class="copy-desc">
          集智能问答、商品上架、运营中台、订单物流、<br />
          财务结算、客服工单于一体的自营商城管理平台，<br />
          内置 AI 智能助手覆盖全业务场景。
        </p>
        <div class="feature-list">
          <div class="feature-item">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polyline points="20 6 9 17 4 12"/>
            </svg>
            <span>智能 RAG 问答</span>
          </div>
          <div class="feature-item">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polyline points="20 6 9 17 4 12"/>
            </svg>
            <span>知识库精准检索</span>
          </div>
          <div class="feature-item">
            <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
              <polyline points="20 6 9 17 4 12"/>
            </svg>
            <span>多角色权限管理</span>
          </div>
        </div>
      </div>

      <div class="login-form-wrapper">
        <div class="form-header">
          <h2>{{ isRegister ? "创建账号" : "欢迎回来" }}</h2>
          <p>{{ isRegister ? "填写信息注册新账号" : "登录您的账号继续" }}</p>
        </div>

        <form class="login-form" @submit.prevent="handleSubmit">
          <div class="form-group">
            <label>账号</label>
            <input v-model="username" placeholder="请输入账号" autocomplete="username" />
          </div>

          <div class="form-group">
            <label>密码</label>
            <input v-model="password" type="password" placeholder="请输入密码" autocomplete="current-password" />
          </div>

          <template v-if="isRegister">
            <div class="form-group">
              <label>显示名称</label>
              <input v-model="displayName" placeholder="请输入姓名" />
            </div>
            <div class="form-group">
              <label>确认密码</label>
              <input v-model="confirmPassword" type="password" placeholder="请再次输入密码" />
            </div>
          </template>

          <div v-if="errorMsg" class="msg msg-error">{{ errorMsg }}</div>
          <div v-if="successMsg" class="msg msg-success">{{ successMsg }}</div>

          <button class="submit-btn" type="submit" :disabled="loading">
            {{ loading ? "处理中..." : (isRegister ? "注 册" : "登 录") }}
          </button>

          <div class="switch-link">
            <span>{{ isRegister ? "已有账号？" : "还没有账号？" }}</span>
            <a href="#" @click.prevent="isRegister = !isRegister; errorMsg = ''; successMsg = ''">
              {{ isRegister ? "去登录" : "立即注册" }}
            </a>
          </div>
        </form>
      </div>
    </div>
  </div>
</template>

<style scoped>
.login-shell {
  min-height: 100vh;
  display: flex;
  align-items: center;
  justify-content: center;
  position: relative;
  overflow: hidden;
  background: #0f172a;
}

.login-bg {
  position: absolute;
  inset: 0;
  background:
    radial-gradient(ellipse at 20% 50%, rgba(59, 130, 246, 0.15) 0%, transparent 60%),
    radial-gradient(ellipse at 80% 20%, rgba(168, 85, 247, 0.12) 0%, transparent 50%),
    radial-gradient(ellipse at 60% 80%, rgba(236, 72, 153, 0.1) 0%, transparent 50%);
}

.login-card {
  position: relative;
  width: 900px;
  max-width: 95vw;
  min-height: 520px;
  display: grid;
  grid-template-columns: 1fr 1fr;
  background: rgba(255, 255, 255, 0.06);
  backdrop-filter: blur(24px);
  -webkit-backdrop-filter: blur(24px);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 24px;
  box-shadow: 0 24px 80px rgba(0, 0, 0, 0.4);
  overflow: hidden;
}

.login-copy {
  padding: 48px 40px;
  display: flex;
  flex-direction: column;
  justify-content: center;
  background: linear-gradient(135deg, rgba(59, 130, 246, 0.1), rgba(168, 85, 247, 0.1));
  border-right: 1px solid rgba(255, 255, 255, 0.08);
}

.logo-mark {
  width: 64px;
  height: 64px;
  margin: 0 0 24px;
  background: linear-gradient(135deg, #3b82f6, #a855f7);
  border-radius: 18px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
  font-weight: 700;
  color: #fff;
  letter-spacing: 1px;
}

.login-copy h1 {
  font-size: 28px;
  font-weight: 700;
  color: #f1f5f9;
  margin: 0 0 8px;
}

.subtitle {
  font-size: 14px;
  color: rgba(255, 255, 255, 0.5);
  margin: 0 0 24px;
  letter-spacing: 0.5px;
}

.copy-desc {
  font-size: 14px;
  color: rgba(255, 255, 255, 0.6);
  line-height: 1.8;
  margin: 0 0 32px;
}

.feature-list {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.feature-item {
  display: flex;
  align-items: center;
  gap: 12px;
  color: rgba(255, 255, 255, 0.7);
  font-size: 14px;
}

.feature-item svg {
  flex-shrink: 0;
  color: #60a5fa;
}

.login-form-wrapper {
  padding: 48px 40px;
  display: flex;
  flex-direction: column;
  justify-content: center;
}

.form-header {
  margin-bottom: 32px;
}

.form-header h2 {
  font-size: 24px;
  font-weight: 700;
  color: #f1f5f9;
  margin: 0 0 8px;
}

.form-header p {
  font-size: 14px;
  color: rgba(255, 255, 255, 0.5);
  margin: 0;
}

.login-form {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.form-group {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.form-group label {
  font-size: 13px;
  font-weight: 500;
  color: rgba(255, 255, 255, 0.7);
}

.form-group input {
  padding: 12px 14px;
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.12);
  border-radius: 10px;
  color: #f1f5f9;
  font-size: 14px;
  outline: none;
  transition: all 0.2s;
}

.form-group input::placeholder {
  color: rgba(255, 255, 255, 0.3);
}

.form-group input:focus {
  border-color: rgba(59, 130, 246, 0.6);
  background: rgba(255, 255, 255, 0.12);
  box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.15);
}

.msg {
  padding: 10px 14px;
  border-radius: 8px;
  font-size: 13px;
  text-align: center;
}

.msg-error {
  background: rgba(239, 68, 68, 0.15);
  color: #fca5a5;
  border: 1px solid rgba(239, 68, 68, 0.3);
}

.msg-success {
  background: rgba(34, 197, 94, 0.15);
  color: #86efac;
  border: 1px solid rgba(34, 197, 94, 0.3);
}

.submit-btn {
  padding: 14px;
  background: linear-gradient(135deg, #3b82f6, #6366f1);
  color: #fff;
  border: none;
  border-radius: 10px;
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.2s;
  letter-spacing: 2px;
  margin-top: 4px;
}

.submit-btn:hover:not(:disabled) {
  background: linear-gradient(135deg, #2563eb, #4f46e5);
  transform: translateY(-1px);
  box-shadow: 0 6px 20px rgba(59, 130, 246, 0.35);
}

.submit-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.switch-link {
  text-align: center;
  font-size: 13px;
  color: rgba(255, 255, 255, 0.5);
}

.switch-link a {
  color: #60a5fa;
  text-decoration: none;
  margin-left: 4px;
  font-weight: 500;
}

.switch-link a:hover {
  color: #93c5fd;
  text-decoration: underline;
}

@media (max-width: 768px) {
  .login-card {
    grid-template-columns: 1fr;
    width: 90vw;
    min-height: auto;
  }

  .login-copy {
    border-right: none;
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    padding: 32px 24px;
  }

  .login-form-wrapper {
    padding: 32px 24px;
  }
}
</style>
