import axios from "axios";

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "/api";

const request = axios.create({
  baseURL: API_BASE_URL,
  timeout: 30000,
  headers: {
    "Content-Type": "application/json"
  }
});

request.interceptors.request.use(
  (config) => {
    // 自动携带 token
    const token = localStorage.getItem("token");
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

request.interceptors.response.use(
  (response) => {
    const data = response.data;
    // 兼容后端统一包装：{ code: 0|200, message: "...", data: ... }
    if (data && typeof data === "object" && "code" in data) {
      if (data.code !== 0 && data.code !== 200) {
        const msg = data.message || data.detail || data.msg || "请求失败";
        return Promise.reject(new Error(msg));
      }
      return data.data ?? data;
    }
    return data;
  },
  (error) => {
    let message = "网络请求失败";
    if (error.response) {
      const data = error.response.data;
      message = data?.message || data?.detail || data?.msg || `服务器错误 (${error.response.status})`;
    } else if (error.request) {
      message = "服务器无响应，请确认后端服务已启动";
    } else {
      message = error.message;
    }
    return Promise.reject(new Error(message));
  }
);

export default request;