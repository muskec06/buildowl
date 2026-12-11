import { Route, Routes } from "react-router";

import { BudgetDetail } from "./BudgetDetail";
import { BudgetEdit, NewBudget } from "./BudgetForm";
import { BudgetList } from "./BudgetList";
import { ExpenseDetail } from "./ExpenseDetail";
import { ExpenseEdit, NewExpense } from "./ExpenseForm";
import { ExpenseList } from "./ExpenseList";
import { Summary } from "./Summary";

/** Screens of the cost module, mounted by the shell under /cost/*. */
export default function CostRoutes() {
  return (
    <Routes>
      <Route index element={<Summary />} />
      <Route path="budgets" element={<BudgetList />} />
      <Route path="budgets/new" element={<NewBudget />} />
      <Route path="budgets/:id" element={<BudgetDetail />} />
      <Route path="budgets/:id/edit" element={<BudgetEdit />} />
      <Route path="expenses" element={<ExpenseList />} />
      <Route path="expenses/new" element={<NewExpense />} />
      <Route path="expenses/:id" element={<ExpenseDetail />} />
      <Route path="expenses/:id/edit" element={<ExpenseEdit />} />
    </Routes>
  );
}
