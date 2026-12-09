import { Route, Routes } from "react-router";

import { ContractDetail } from "./ContractDetail";
import { ContractForm } from "./ContractForm";
import { ContractList } from "./ContractList";

/** Screens of the contract module, mounted by the shell under /contract/*. */
export default function ContractRoutes() {
  return (
    <Routes>
      <Route index element={<ContractList />} />
      <Route path="new" element={<ContractForm mode="create" />} />
      <Route path=":id" element={<ContractDetail />} />
      <Route path=":id/edit" element={<ContractForm mode="edit" />} />
      <Route path=":id/correct" element={<ContractForm mode="correct" />} />
    </Routes>
  );
}
