import type { ReactNode } from "react";

import { ContextPanel } from "@/app/ContextPanel";

import type { DocumentOut } from "./DocumentHeader";

/** Screen of one document: the document, with its history, comments and files beside it
 *  (below it when the screen is narrow). */
export function DocumentPage({ document, children }: { document: DocumentOut; children: ReactNode }) {
  return (
    <div className="flex min-h-full flex-col lg:flex-row">
      <div className="min-w-0 flex-1 space-y-4 p-4 sm:p-6">{children}</div>
      <ContextPanel documentId={document.id} canComment={document.actions.includes("comment")} />
    </div>
  );
}
