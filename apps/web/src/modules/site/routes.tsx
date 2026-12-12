import { Navigate, Route, Routes } from "react-router";

import { Gallery } from "./Gallery";
import { Upload } from "./Upload";

/** Screens of the site module, mounted by the shell under /site/*. */
export default function SiteRoutes() {
  return (
    <Routes>
      <Route index element={<Navigate to="photos" replace />} />
      <Route path="photos" element={<Gallery />} />
      <Route path="photos/upload" element={<Upload />} />
    </Routes>
  );
}
