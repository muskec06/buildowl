import { Route, Routes } from "react-router";

import { ChequeDetail } from "./ChequeDetail";
import { NewCheque } from "./ChequeForm";
import { ChequeList } from "./ChequeList";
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
      <Route path="cheques" element={<ChequeList />} />
      <Route path="cheques/new" element={<NewCheque />} />
      <Route path="cheques/:id" element={<ChequeDetail />} />
    </Routes>
  );
}
