export function formatNumber(value: number, maximumFractionDigits = 2): string {
  return new Intl.NumberFormat("zh-CN", { maximumFractionDigits }).format(value);
}

export function formatDateTime(value: string | null | undefined): string {
  if (!value) return "暂无记录";
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return value;
  return new Intl.DateTimeFormat("zh-CN", {
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  }).format(date);
}

export function taskTone(status: string): "danger" | "progress" | "success" {
  if (status.includes("差异") || status.includes("失败")) return "danger";
  if (status.includes("处理") || status.includes("进行") || status.includes("pending")) {
    return "progress";
  }
  return "success";
}
