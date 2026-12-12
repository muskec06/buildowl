import { ArrowLeft, Upload } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router";

import { ApiError, api, call, type Schemas } from "@/api/client";
import { useProject } from "@/app/project";
import { Badge, Button, Card, EmptyState, FileButton, Table, Td, Th, Tr, useToast, type Tone } from "@/design";
import { useI18n } from "@/i18n";

import { useRefreshPlan } from "./schedule";

type Result = Schemas["ImportResult"];
type Action = Result["rows"][number]["action"];

const TONE: Record<Action, Tone> = { create: "success", update: "brand", unchanged: "neutral", delete: "warning", error: "danger" };
const ACTIONS: Action[] = ["create", "update", "unchanged", "delete", "error"];

function send(projectId: string, file: File, dryRun: boolean) {
  const form = new FormData();
  form.append("file", file);
  return call(
    api.POST("/api/v1/schedule/import", {
      params: { query: { project_id: projectId, dry_run: dryRun } },
      body: form as never,
      bodySerializer: (b: unknown) => b as FormData,
    }),
  );
}

/** /schedule/import — MS Project XML: preview what changes, then apply. */
export function ImportScreen() {
  const { t, tx } = useI18n();
  const { current, can } = useProject();
  const navigate = useNavigate();
  const toast = useToast();
  const refresh = useRefreshPlan(current?.id ?? "");
  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<Result | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState<"preview" | "apply" | null>(null);
  if (!current) return <EmptyState title={t("shell.project.none")} />;
  if (!can("schedule.write") || !can("core.structure.write")) return <EmptyState title={t("schedule.import.denied")} />;
  const projectId = current.id;

  async function run(kind: "preview" | "apply", picked: File) {
    setBusy(kind);
    setError(null);
    try {
      const out = await send(projectId, picked, kind === "preview");
      if (kind === "preview") setResult(out);
      else {
        await refresh();
        toast({ tone: "success", title: t("schedule.import.done") });
        navigate("/schedule");
      }
    } catch (e) {
      setError(tx(`error.${e instanceof ApiError ? e.code : "network"}`));
      if (kind === "preview") setResult(null);
    } finally {
      setBusy(null);
    }
  }

  const changes = result ? (result.counts.create ?? 0) + (result.counts.update ?? 0) + (result.counts.delete ?? 0) : 0;
  return (
    <div className="space-y-4 p-4 sm:p-6">
      <div>
        <Link to="/schedule" className="inline-flex items-center gap-1 text-sm text-brand hover:underline">
          <ArrowLeft className="size-4" aria-hidden /> {t("schedule.title")}
        </Link>
        <h1 className="text-xl font-semibold text-fg">{t("schedule.import.title")}</h1>
        <p className="text-sm text-fg-muted">{t("schedule.import.intro")}</p>
      </div>
      <Card>
        <div className="flex flex-wrap items-center gap-3">
          <FileButton
            variant="secondary"
            accept=".xml,application/xml,text/xml"
            icon={<Upload className="size-4" aria-hidden />}
            loading={busy === "preview"}
            onFiles={(files) => {
              const picked = files[0];
              if (!picked) return;
              setFile(picked);
              void run("preview", picked);
            }}
          >
            {t("schedule.import.pick")}
          </FileButton>
          {file && <span className="text-sm text-fg-muted">{file.name}</span>}
        </div>
        {error && (
          <p role="alert" className="mt-3 text-sm text-danger">
            {error}
          </p>
        )}
      </Card>
      {result && file && (
        <Card
          title={t("schedule.import.preview")}
          actions={
            <Button disabled={result.cycle || changes === 0} loading={busy === "apply"} onClick={() => void run("apply", file)}>
              {t("schedule.import.apply")}
            </Button>
          }
        >
          <div className="mb-3 flex flex-wrap gap-2" aria-label={t("schedule.import.summary")}>
            {ACTIONS.filter((a) => result.counts[a]).map((a) => (
              <Badge key={a} tone={TONE[a]}>
                {t(`schedule.import.action.${a}`)}: {result.counts[a]}
              </Badge>
            ))}
          </div>
          {result.start_date && <p className="mb-3 text-sm text-fg-muted">{t("schedule.import.start", { date: result.start_date.split("-").reverse().join(".") })}</p>}
          {result.cycle && (
            <p role="alert" className="mb-3 text-sm text-danger">
              {t("error.schedule_cycle")}
            </p>
          )}
          <Table aria-label={t("schedule.import.preview")}>
            <thead>
              <Tr>
                <Th>{t("schedule.import.kind")}</Th>
                <Th>{t("schedule.field.code")}</Th>
                <Th>{t("structure.field.name")}</Th>
                <Th>{t("schedule.import.action")}</Th>
              </Tr>
            </thead>
            <tbody>
              {result.rows.map((r, i) => (
                <Tr key={`${r.kind}-${r.code}-${i}`}>
                  <Td>{t(`schedule.import.kind.${r.kind}`)}</Td>
                  <Td>
                    <span className="font-medium">{r.code || "—"}</span>
                  </Td>
                  <Td>{r.name || "—"}</Td>
                  <Td>
                    <span className="flex flex-wrap items-center gap-2">
                      <Badge tone={TONE[r.action]}>{t(`schedule.import.action.${r.action}`)}</Badge>
                      {r.error && <span className="text-sm text-danger">{tx(`error.${r.error}`)}</span>}
                    </span>
                  </Td>
                </Tr>
              ))}
            </tbody>
          </Table>
        </Card>
      )}
    </div>
  );
}
