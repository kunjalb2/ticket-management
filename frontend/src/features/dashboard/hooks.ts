import { useQuery } from "@tanstack/react-query";
import { api } from "../../api/client";

/** Shared query namespace for dashboard reads. */
export const DASHBOARD_KEY = "dashboard";

/**
 * The single role-discriminated dashboard payload (feature 005, research
 * D3) — one fetch per page load; sections are null per the caller's role.
 */
export function useDashboard() {
  return useQuery({
    queryKey: [DASHBOARD_KEY],
    queryFn: async () => {
      const { data, error } = await api.GET("/api/dashboard");
      if (error) throw new Error("Failed to load dashboard");
      return data;
    },
  });
}
