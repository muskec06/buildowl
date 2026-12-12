import { Link } from "react-router";

import type { WidgetProps } from "@/app/dashboard/types";
import { useI18n } from "@/i18n";

import { CurveBlock } from "./curve";

/** Dashboard tile: planned vs actual physical progress (weekly). */
export function ScheduleCurve({ projectId }: WidgetProps) {
  const { t } = useI18n();
  return (
    <div className="space-y-2" data-widget="schedule.curve">
      <CurveBlock projectId={projectId} basis="week" height={220} />
      <Link to="/schedule" className="text-sm text-brand hover:underline">
        {t("widget.schedule.curve.open")}
      </Link>
    </div>
  );
}
