import { Navigate, Route, Routes } from "react-router";

import { Gallery } from "./Gallery";
import { PunchDetail } from "./PunchDetail";
import { NewPunch, PunchEdit } from "./PunchForm";
import { PunchList } from "./PunchList";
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
      <Route path="punch" element={<PunchList />} />
      <Route path="punch/new" element={<NewPunch />} />
      <Route path="punch/:id" element={<PunchDetail />} />
      <Route path="punch/:id/edit" element={<PunchEdit />} />
    </Routes>
  );
}
