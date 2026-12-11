import { useQuery } from "@tanstack/react-query";
import { api } from "./api";

export const useDocuments = () => useQuery({ queryKey: ["documents"], queryFn: api.documents,
  refetchInterval: (q) => (q.state.data?.some((d) => d.status === "processing") ? 1500 : false) });
export const useStats = () => useQuery({ queryKey: ["stats"], queryFn: api.stats, refetchInterval: 15000 });
export const useActivity = (limit: number, type?: string) => useQuery({ queryKey: ["activity", limit, type], queryFn: () => api.activity(limit, type) });
export const useConversations = () => useQuery({ queryKey: ["conversations"], queryFn: api.conversations });
export const useSettings = () => useQuery({ queryKey: ["settings"], queryFn: api.settings });
