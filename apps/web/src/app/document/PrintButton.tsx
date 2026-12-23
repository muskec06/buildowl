import { useMutation } from "@tanstack/react-query";
import { Printer } from "lucide-react";
import { useEffect, useState } from "react";

import { ApiError, api, call, type Schemas } from "@/api/client";
import { isNativeApp } from "@/app/push/push";
import { useParties } from "@/app/reference";
import { Button, PrintSheet, useToast, type PrintSignature } from "@/design";
import { useI18n } from "@/i18n";

import type { DocumentOut, Printout } from "./DocumentHeader";

type Loaded = { info: Schemas["PrintoutOut"]; party: Schemas["PartyDetailOut"] | null };

/** Prints an A4 copy of the document for signature; the browser's dialog also saves it as PDF. */
export function PrintButton({ document, printout }: { document: DocumentOut; printout: Printout }) {
  const { t, tx } = useI18n();
  const toast = useToast();
  const parties = useParties();
  const [sheet, setSheet] = useState<Loaded | null>(null);

  const load = useMutation({
    mutationFn: async (): Promise<Loaded> => {
      const [info, party] = await Promise.all([
        call(api.GET("/api/v1/documents/{document_id}/printout", { params: { path: { document_id: document.id } } })),
        // Address and tax number need their own permission; the name alone is always known.
        call(api.GET("/api/v1/parties/{party_id}", { params: { path: { party_id: printout.partyId } } })).catch((e: unknown) => {
          if (e instanceof ApiError && (e.status === 403 || e.status === 404)) return null;
          throw e;
        }),
      ]);
      return { info, party };
    },
    onSuccess: setSheet,
    onError: (e) => toast({ tone: "danger", title: tx(`error.${e instanceof ApiError ? e.code : "network"}`) }),
  });

  useEffect(() => {
    if (!sheet) return;
    const done = () => setSheet(null);
    window.addEventListener("afterprint", done);
    window.print();
    return () => window.removeEventListener("afterprint", done);
  }, [sheet]);

  if (isNativeApp()) return null;

  const signatures = (info: Loaded["info"], partyName: string): PrintSignature[] => [
    { role: t("print.prepared_by"), name: info.prepared_by },
    ...(info.steps.length > 0
      ? info.steps.map((s) => ({
          role: info.steps.length > 1 ? `${t("print.approval")} (${t("doc.step", { n: s.sequence })})` : t("print.approval"),
          name: s.status === "approved" ? [s.decided_by, s.on_behalf_of && `(${t("delegation.for", { name: s.on_behalf_of })})`].filter(Boolean).join(" ") : null,
          at: s.status === "approved" ? s.decided_at : null,
        }))
      : [{ role: t("print.approval"), name: info.approved_by, at: info.approved_by ? document.approved_at : null }]),
    { role: printout.role, name: partyName },
  ];
  const partyName = sheet?.party?.name ?? parties.name(printout.partyId) ?? "";

  return (
    <>
      <Button size="sm" variant="secondary" icon={<Printer className="size-4" aria-hidden />} loading={load.isPending} onClick={() => load.mutate()}>
        {t("print.action")}
      </Button>
      {sheet && (
        <PrintSheet
          issuer={sheet.info.org_name}
          project={[sheet.info.project_code, sheet.info.project_name].filter(Boolean).join(" — ")}
          heading={printout.heading}
          number={document.number}
          notice={document.status === "approved" ? null : t(document.status === "cancelled" ? "print.cancelled" : "print.not_approved")}
          party={{ role: printout.role, name: partyName, taxNo: sheet.party?.tax_no, address: sheet.party?.address }}
          signatures={signatures(sheet.info, partyName)}
        >
          {printout.content}
        </PrintSheet>
      )}
    </>
  );
}
