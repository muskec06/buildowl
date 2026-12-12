import { Route, Routes } from "react-router";

import { PlanScreen } from "./PlanScreen";

/** Screens of the schedule module, mounted by the shell under /schedule/*. */
export default function ScheduleRoutes() {
  return (
    <Routes>
      <Route index element={<PlanScreen />} />
    </Routes>
  );
}
