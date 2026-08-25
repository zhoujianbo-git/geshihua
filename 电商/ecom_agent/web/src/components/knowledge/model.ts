export type { KnowledgeDocument } from "@/types";

export const RAG_STAGES = [
  { name: "查询预处理", file: "query_preprocessor.py", description: "补全和规范检索表达" },
  { name: "混合召回", file: "retriever.py / bm25_retriever.py", description: "结合向量检索与 BM25" },
  { name: "候选重排序", file: "reranker.py", description: "对候选知识片段重新排序" },
  { name: "提示词组装", file: "prompt_template.py", description: "将知识上下文交给业务 Agent" },
] as const;
