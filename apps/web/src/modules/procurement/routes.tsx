import { Route, Routes } from "react-router";

import { OrderDetail } from "./OrderDetail";
import { NewOrder, OrderEdit } from "./OrderForm";
import { OrderList } from "./OrderList";
import { RequestDetail } from "./RequestDetail";
import { NewRequest, RequestEdit } from "./RequestForm";
import { RequestList } from "./RequestList";

/** Screens of the procurement module, mounted by the shell under /procurement/*. */
export default function ProcurementRoutes() {
  return (
    <Routes>
      <Route index element={<RequestList />} />
      <Route path="requests/new" element={<NewRequest />} />
      <Route path="requests/:id" element={<RequestDetail />} />
      <Route path="requests/:id/edit" element={<RequestEdit />} />
      <Route path="orders" element={<OrderList />} />
      <Route path="orders/new" element={<NewOrder />} />
      <Route path="orders/:id" element={<OrderDetail />} />
      <Route path="orders/:id/edit" element={<OrderEdit />} />
    </Routes>
  );
}
