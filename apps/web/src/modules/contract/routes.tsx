import { Route, Routes } from "react-router";

import { ClaimDetail } from "./ClaimDetail";
import { ClaimEdit, NewClaim } from "./ClaimForm";
import { ClaimList } from "./ClaimList";
import { CloseoutRecord } from "./CloseoutRecord";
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
      <Route path=":id/claims/new" element={<NewClaim />} />
      <Route path="closeout/:entityId" element={<CloseoutRecord />} />
      <Route path="claims" element={<ClaimList />} />
      <Route path="claims/:claimId" element={<ClaimDetail />} />
      <Route path="claims/:claimId/edit" element={<ClaimEdit mode="edit" />} />
      <Route path="claims/:claimId/correct" element={<ClaimEdit mode="correct" />} />
    </Routes>
  );
}
