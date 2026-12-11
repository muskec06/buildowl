import { Suspense } from "react";

import { useProject } from "@/app/project";
import { Skeleton } from "@/design";
import { MODULE_SECTIONS } from "@/modules";

/** What a slot passes to every section: the host record and its project. */
export interface SectionProps {
  entityId: string;
  projectId: string;
}

/** Renders the other modules' sections registered for `name` (see MODULE_SECTIONS). */
export function Slot({ name, ...props }: SectionProps & { name: string }) {
  const { can } = useProject();
  const sections = (MODULE_SECTIONS[name] ?? []).filter((s) => can(s.permission));
  return (
    <>
      {sections.map(({ key, component: Section }) => (
        <Suspense key={key} fallback={<Skeleton className="h-24 w-full" />}>
          <Section {...props} />
        </Suspense>
      ))}
    </>
  );
}
