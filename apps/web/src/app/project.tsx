import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import type { Shell } from "@/api/hooks";

type Project = Shell["projects"][number];
const KEY = "buildowl.project";

interface ProjectState {
  projects: Project[];
  current: Project | null;
  select: (id: string) => void;
  /** UI hint only (the server checks every request): granted org-wide or in the current project. */
  can: (permission: string) => boolean;
  /** Granted for the whole organization (administration pages; a project role is not enough). */
  canOrg: (permission: string) => boolean;
}

const ProjectContext = createContext<ProjectState | null>(null);

/** Selected project (remembered on this device); screens filter by it. */
export function ProjectProvider({
  projects,
  permissions = [],
  children,
}: {
  projects: Project[];
  permissions?: string[];
  children: ReactNode;
}) {
  const [id, setId] = useState<string | null>(() => localStorage.getItem(KEY));
  const current = projects.find((p) => p.id === id) ?? projects[0] ?? null;
  useEffect(() => {
    if (current) localStorage.setItem(KEY, current.id);
  }, [current]);
  const value = useMemo(
    () => ({
      projects,
      current,
      select: setId,
      canOrg: (permission: string) => permissions.includes(permission),
      can: (permission: string) => permissions.includes(permission) || (current?.permissions ?? []).includes(permission),
    }),
    [projects, current, permissions],
  );
  return <ProjectContext.Provider value={value}>{children}</ProjectContext.Provider>;
}

export function useProject(): ProjectState {
  const ctx = useContext(ProjectContext);
  if (!ctx) throw new Error("useProject outside ProjectProvider");
  return ctx;
}
