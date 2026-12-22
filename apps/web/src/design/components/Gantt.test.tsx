import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { I18nProvider } from "@/i18n";

import { Gantt, addDays, dayNumber, ganttRange, ganttTicks, type GanttRow } from "./Gantt";

const ROWS: GanttRow[] = [
  { id: "a", code: "A10", name: "Örnek kazı", start: "2027-01-04", finish: "2027-01-06", critical: true,
    baselineStart: "2027-01-04", baselineFinish: "2027-01-05", actualStart: "2027-01-04" },
  { id: "b", code: "A20", name: "Örnek beton", start: "2027-01-07", finish: "2027-01-08" },
  { id: "m", code: "M1", name: "Örnek bitiş", start: "2027-01-08", finish: "2027-01-08", milestone: true },
];

describe("gantt helpers", () => {
  it("does calendar arithmetic without time zones", () => {
    expect(dayNumber("1970-01-02")).toBe(1);
    expect(addDays("2027-01-31", 1)).toBe("2027-02-01");
    expect(addDays("2027-03-01", -1)).toBe("2027-02-28");
    const { first, last } = ganttRange(ROWS, "2027-01-20");
    expect([first, last]).toEqual([dayNumber("2027-01-01"), dayNumber("2027-01-27")]);
  });

  it("puts ticks on days, Mondays or month starts", () => {
    const first = dayNumber("2027-01-01");
    const last = dayNumber("2027-03-01");
    expect(ganttTicks(first, first + 6, "day", "tr").map((t) => t.label)).toEqual(["1", "2", "3", "4", "5", "6", "7"]);
    const weeks = ganttTicks(first, last, "week", "tr");
    expect(weeks[0]!.label).toBe("04.01");
    expect(ganttTicks(first, last, "month", "en").map((t) => t.label)).toEqual(["Jan 2027", "Feb 2027", "Mar 2027"]);
  });
});

describe("Gantt", () => {
  function draw(props: Partial<Parameters<typeof Gantt>[0]> = {}) {
    return render(
      <I18nProvider>
        <Gantt label="Plan" rows={ROWS} links={[{ id: "1", from: "a", to: "b", kind: "FS" }]} scale="day" today="2027-01-05" {...props} />
      </I18nProvider>,
    );
  }

  it("draws bars, baseline, actual fill, links and today", () => {
    const { container } = draw();
    expect(screen.getByTestId("gantt-bar-A10").dataset.critical).toBe("true");
    expect(screen.getByTestId("gantt-baseline-A10")).toBeTruthy();
    expect(screen.getByTestId("gantt-actual-A10")).toBeTruthy();
    expect(screen.queryByTestId("gantt-actual-A20")).toBeNull();
    expect(screen.getByTestId("gantt-today")).toBeTruthy();
    expect(container.querySelectorAll("path[marker-end]")).toHaveLength(1);
    expect(screen.getByRole("button", { name: /A10 Örnek kazı · 04\.01\.2027 – 06\.01\.2027 · Temel plan: .* · Kritik/ })).toBeTruthy();
  });

  it("moves focus with the keyboard, opens and asks to move", () => {
    const onOpen = vi.fn();
    const onMove = vi.fn();
    const onScaleChange = vi.fn();
    draw({ onOpen, onMove, onScaleChange });
    const first = screen.getByRole("button", { name: /^A10/ });
    expect(first.tabIndex).toBe(0);
    first.focus();
    fireEvent.keyDown(first, { key: "ArrowDown" });
    const second = screen.getByRole("button", { name: /^A20/ });
    expect(document.activeElement).toBe(second);
    expect(second.tabIndex).toBe(0);
    fireEvent.keyDown(second, { key: "ArrowRight" });
    expect(onMove).toHaveBeenCalledWith("b", "2027-01-08");
    fireEvent.keyDown(second, { key: "Enter" });
    expect(onOpen).toHaveBeenCalledWith("b");
    fireEvent.click(screen.getByRole("button", { name: "Hafta" }));
    expect(onScaleChange).toHaveBeenCalledWith("week");
  });

  it("drags a bar by whole days", () => {
    const onMove = vi.fn();
    draw({ onMove });
    const bar = screen.getByTestId("gantt-bar-A20").querySelector("rect")!;
    fireEvent.pointerDown(bar, { clientX: 100, pointerId: 1 });
    fireEvent.pointerMove(bar, { clientX: 160, pointerId: 1 });
    fireEvent.pointerUp(bar, { pointerId: 1 });
    expect(onMove).toHaveBeenCalledWith("b", "2027-01-09");
  });

  it("draws only the rows near the visible part of a long program", () => {
    const many = Array.from({ length: 500 }, (_, i) => ({ id: `r${i}`, code: `N${i}`, name: "Örnek", start: "2027-01-04", finish: "2027-01-05" }));
    draw({ rows: many, links: [{ id: "l", from: "r498", to: "r499", kind: "FS" }] });
    expect(screen.getAllByRole("listitem").length).toBeLessThan(120);
    const first = screen.getByRole("button", { name: /^N0 / });
    first.focus();
    fireEvent.keyDown(first, { key: "End" });
    expect(document.activeElement).toBe(screen.getByRole("button", { name: /^N499 / }));
    expect(screen.queryByRole("button", { name: /^N0 / })).toBeNull();
    expect(screen.getAllByRole("listitem").length).toBeLessThan(120);
  });
});
