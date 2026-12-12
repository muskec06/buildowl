import { Navigate, Route, Routes } from "react-router";

import { Gallery } from "./Gallery";
import { ProgressSummary } from "./ProgressSummary";
import { ReportDetail } from "./ReportDetail";
import { NewReport, ReportEdit } from "./ReportForm";
import { ReportList } from "./ReportList";
import { Upload } from "./Upload";

/** Screens of the site module, mounted by the shell under /site/*. */
export default function SiteRoutes() {
  return (
    <Routes>
      <Route index element={<Navigate to="photos" replace />} />
      <Route path="photos" element={<Gallery />} />
      <Route path="photos/upload" element={<Upload />} />
      <Route path="reports" element={<ReportList />} />
      <Route path="reports/new" element={<NewReport />} />
      <Route path="reports/:id" element={<ReportDetail />} />
      <Route path="reports/:id/edit" element={<ReportEdit />} />
      <Route path="progress" element={<ProgressSummary />} />
    </Routes>
  );
}
