import { Badge, type Tone } from "@/design";
import { useI18n } from "@/i18n";

import type { Schemas } from "@/api/client";

export type PartyRole = "subcontractor" | "supplier" | "consultant" | "client" | "other";
export const PARTY_ROLES: PartyRole[] = ["subcontractor", "supplier", "consultant", "client", "other"];
export type DocumentKind = Schemas["SupplierDocumentIn"]["kind"];
export const DOCUMENT_KINDS: DocumentKind[] = [
  "tax_certificate",
  "signature_circular",
  "trade_registry",
  "insurance",
  "quality_certificate",
  "other",
];
type Validity = Schemas["SupplierDocumentOut"]["validity"];

const VALIDITY_TONE: Record<Validity, Tone> = { open: "neutral", valid: "success", expiring: "warning", expired: "danger" };

export function ValidityBadge({ validity }: { validity: Validity }) {
  const { t } = useI18n();
  return <Badge tone={VALIDITY_TONE[validity]}>{t(`supplier.validity.${validity}`)}</Badge>;
}

/** Role tags as text ("Taşeron, Tedarikçi"). */
export function useRoleLabel() {
  const { t } = useI18n();
  return (roles: readonly string[]) =>
    roles.map((r) => (PARTY_ROLES.includes(r as PartyRole) ? t(`party.role.${r as PartyRole}`) : r)).join(", ");
}
