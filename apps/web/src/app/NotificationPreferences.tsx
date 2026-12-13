import { useState } from "react";

import { useNotificationPreferences, useSetNotificationPreference } from "@/api/hooks";
import { Card, Checkbox, Skeleton, Table, Td, Th, Tr, useToast } from "@/design";
import { useI18n } from "@/i18n";

/** Which notification kinds arrive on which channel (in-app, e-mail when configured). */
export function NotificationPreferences() {
  const { t, tx } = useI18n();
  const toast = useToast();
  const prefs = useNotificationPreferences();
  const set = useSetNotificationPreference();
  // A switch shows its new state at once, until the server answers (refused: back to before).
  const [pending, setPending] = useState<Record<string, boolean>>({});
  const change = (kind: string, channel: string, enabled: boolean) => {
    const key = `${kind}/${channel}`;
    setPending((p) => ({ ...p, [key]: enabled }));
    set.mutate(
      { kind, channel, enabled },
      {
        onError: () => toast({ tone: "danger", title: t("prefs.failed") }),
        onSettled: () =>
          setPending((p) => {
            const next = { ...p };
            delete next[key];
            return next;
          }),
      },
    );
  };
  const kinds = Object.entries(prefs.data ?? {});
  const channels = Object.keys(kinds[0]?.[1] ?? {});
  return (
    <div className="space-y-4 p-4 sm:p-6">
      <h1 className="text-xl font-semibold text-fg">{t("prefs.title")}</h1>
      <Card>
        {!prefs.data ? (
          <Skeleton className="h-32 w-full" />
        ) : (
          <>
            <p className="mb-3 text-sm text-fg-muted">{t("prefs.body")}</p>
            <Table>
              <thead>
                <Tr>
                  <Th>{t("prefs.kind")}</Th>
                  {channels.map((c) => (
                    <Th key={c}>{tx(`prefs.channel.${c}`)}</Th>
                  ))}
                </Tr>
              </thead>
              <tbody>
                {kinds.map(([kind, byChannel]) => (
                  <Tr key={kind}>
                    <Td>{tx(`prefs.kind.${kind}`)}</Td>
                    {channels.map((c) => (
                      <Td key={c}>
                        <Checkbox
                          label={`${tx(`prefs.kind.${kind}`)} — ${tx(`prefs.channel.${c}`)}`}
                          hideLabel
                          checked={pending[`${kind}/${c}`] ?? byChannel[c] ?? true}
                          onChange={(e) => change(kind, c, e.target.checked)}
                        />
                      </Td>
                    ))}
                  </Tr>
                ))}
              </tbody>
            </Table>
          </>
        )}
      </Card>
    </div>
  );
}
