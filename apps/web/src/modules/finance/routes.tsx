import { Route, Routes } from "react-router";

import { PaymentDetail } from "./PaymentDetail";
import { PaymentEdit, NewPayment } from "./PaymentForm";
import { PaymentList } from "./PaymentList";

/** Screens of the finance module, mounted by the shell under /finance/*. */
export default function FinanceRoutes() {
  return (
    <Routes>
      <Route index element={<PaymentList />} />
      <Route path="payments/new" element={<NewPayment />} />
      <Route path="payments/:id" element={<PaymentDetail />} />
      <Route path="payments/:id/edit" element={<PaymentEdit />} />
    </Routes>
  );
}
