import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { useNavigate } from "react-router";

import { api, call } from "@/api/client";

import { pushPlugin, startPush } from "./push";

/** In the mobile app, when the server has push on: register this phone (D-140). */
export function usePush() {
  const navigate = useNavigate();
  const native = pushPlugin() !== undefined;
  const prefs = useQuery({
    queryKey: ["notifications", "preferences"],
    queryFn: () => call(api.GET("/api/v1/notifications/preferences")),
    enabled: native,
  });
  const serverPush = Object.values(prefs.data ?? {}).some((byChannel) => "push" in byChannel);
  useEffect(() => {
    if (!native || !serverPush) return;
    let cleanup = () => {};
    let gone = false;
    void startPush((path) => navigate(path)).then((stop) => (gone ? stop() : (cleanup = stop)));
    return () => {
      gone = true;
      cleanup();
    };
  }, [native, serverPush, navigate]);
}
