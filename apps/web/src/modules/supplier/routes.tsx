import { Route, Routes } from "react-router";

import { SupplierDetail } from "./SupplierDetail";
import { NewSupplier, SupplierEdit } from "./SupplierForm";
import { SupplierList } from "./SupplierList";

/** Screens of the supplier module ("Firmalar"), mounted by the shell under /supplier/*. */
export default function SupplierRoutes() {
  return (
    <Routes>
      <Route index element={<SupplierList />} />
      <Route path="new" element={<NewSupplier />} />
      <Route path=":id" element={<SupplierDetail />} />
      <Route path=":id/edit" element={<SupplierEdit />} />
    </Routes>
  );
}
