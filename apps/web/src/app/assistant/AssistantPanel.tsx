import { SendHorizontal, TriangleAlert, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";

import { ApiError } from "@/api/client";
import { useAssistantChat, type ChatAnswer } from "@/api/hooks";
import { Badge, Button, EmptyState, Textarea } from "@/design";
import { useI18n } from "@/i18n";

type Entry = { role: "user"; text: string } | { role: "assistant"; text: string; answer?: ChatAnswer; error?: string };

/** Right-hand assistant chat (D-134): answers come from the modules' read-only tools; every
 *  tool used links to the screen with the same figures, unverified numbers are flagged. */
export function AssistantPanel({
  projectId,
  screenLabel,
  onClose,
}: {
  projectId?: string;
  screenLabel: (path: string) => string;
  onClose: () => void;
}) {
  const { t, tx } = useI18n();
  const chat = useAssistantChat();
  const [entries, setEntries] = useState<Entry[]>([]);
  const [question, setQuestion] = useState("");

  const ask = () => {
    const text = question.trim();
    if (!text || chat.isPending) return;
    const history = entries.slice(-6).map((e) => ({ role: e.role, text: e.text }));
    setEntries((prev) => [...prev, { role: "user", text }]);
    setQuestion("");
    chat.mutate(
      { question: text, project_id: projectId ?? null, history },
      {
        onSuccess: (answer) => setEntries((prev) => [...prev, { role: "assistant", text: answer.answer, answer }]),
        onError: (error) => {
          const code = error instanceof ApiError ? error.code : "network";
          setEntries((prev) => [...prev, { role: "assistant", text: "", error: tx(`error.${code}`) }]);
        },
      },
    );
  };

  const usage = chat.data?.usage;
  return (
    <aside
      aria-label={t("assistant.title")}
      className="fixed inset-0 z-30 flex flex-col border-l border-border bg-surface md:static md:w-96 md:shrink-0"
    >
      <div className="flex h-14 shrink-0 items-center justify-between border-b border-border px-4">
        <h2 className="text-base font-semibold text-fg">{t("assistant.title")}</h2>
        <Link to="/assistant/report" className="ml-auto mr-2 text-sm text-brand underline">
          {t("assistant.report.open")}
        </Link>
        <Button variant="ghost" size="sm" aria-label={t("assistant.chat.close")} icon={<X className="size-4" aria-hidden />} onClick={onClose} />
      </div>
      <ol aria-label={t("assistant.chat.messages")} className="min-h-0 flex-1 space-y-3 overflow-y-auto p-4 text-sm">
        {entries.length === 0 && (
          <li>
            <EmptyState title={t("assistant.chat.empty")} body={t("assistant.chat.hint")} />
          </li>
        )}
        {entries.map((e, i) =>
          e.role === "user" ? (
            <li key={i} className="ml-8 rounded-md bg-muted p-2 text-fg">
              {e.text}
            </li>
          ) : (
            <li key={i} className="mr-8 space-y-2 rounded-md border border-border p-2 text-fg">
              {e.error ? (
                <p role="alert" className="text-danger">
                  {e.error}
                </p>
              ) : (
                <p className="whitespace-pre-wrap">{e.text}</p>
              )}
              {e.answer && e.answer.unverified.length > 0 && (
                <Badge tone="warning">
                  <TriangleAlert className="size-3" aria-hidden />
                  {t("assistant.chat.unverified", { numbers: e.answer.unverified.join(", ") })}
                </Badge>
              )}
              {e.answer && e.answer.tools.length > 0 && (
                <ul aria-label={t("assistant.chat.sources")} className="flex flex-wrap gap-2">
                  {e.answer.tools.map((tool) => (
                    <li key={tool.name}>
                      <Link to={tool.web_path} className="text-brand underline">
                        {screenLabel(tool.web_path)}
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ),
        )}
        {chat.isPending && <li className="text-fg-muted">{t("assistant.chat.thinking")}</li>}
      </ol>
      <form
        className="space-y-2 border-t border-border p-4"
        onSubmit={(event) => {
          event.preventDefault();
          ask();
        }}
      >
        <Textarea
          aria-label={t("assistant.chat.question")}
          placeholder={t("assistant.chat.placeholder")}
          rows={3}
          maxLength={2000}
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              ask();
            }
          }}
        />
        <div className="flex items-center justify-between gap-2">
          <span className="text-xs text-fg-muted">
            {usage ? t("assistant.chat.usage", { used: String(usage.user_questions), limit: String(usage.user_limit) }) : t("assistant.chat.privacy")}
          </span>
          <Button type="submit" size="sm" loading={chat.isPending} disabled={!question.trim()} icon={<SendHorizontal className="size-4" aria-hidden />}>
            {t("assistant.chat.send")}
          </Button>
        </div>
      </form>
    </aside>
  );
}
