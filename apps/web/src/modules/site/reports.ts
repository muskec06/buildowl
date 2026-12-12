import { useQuery } from "@tanstack/react-query";

import { api, call, type Schemas } from "@/api/client";

export type ReportDetail = Schemas["DailyReportDetailOut"];
export type Report = Schemas["DailyReportOut"];
export const WEATHER = ["sunny", "cloudy", "rainy", "snowy", "windy", "foggy"] as const;
export const REPORT_STATUSES = ["draft", "pending", "approved", "cancelled"] as const;

export function useReport(id: string) {
  return useQuery({
    queryKey: ["document-owner", "site-report", id],
    queryFn: () => call(api.GET("/api/v1/site/reports/{report_id}", { params: { path: { report_id: id } } })),
  });
}

/** "6" → 6; "" or not a whole number → null (the form reports it). */
export function wholeNumber(text: string): number | null {
  const t = text.trim();
  return /^-?\d+$/.test(t) ? Number(t) : null;
}
