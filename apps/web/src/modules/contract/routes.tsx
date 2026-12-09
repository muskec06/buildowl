import { Route, Routes } from "react-router";

import { ContractDetail } from "./ContractDetail";
import { ContractList } from "./ContractList";

/** Screens of the contract module, mounted by the shell under /contract/*. */
export default function ContractRoutes() {
  return (
    <Routes>
      <Route index element={<ContractList />} />
      <Route path=":id" element={<ContractDetail />} />
    </Routes>
  );
}
