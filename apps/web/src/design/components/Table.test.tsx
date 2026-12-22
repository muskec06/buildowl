import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { Table, Td, Th, Tr } from "./Table";

afterEach(cleanup);

function Lines({ rows }: { rows: string[] }) {
  return (
    <Table aria-label="Kalemler">
      <thead>
        <tr>
          <Th>#</Th>
          <Th>Malzeme</Th>
          <Th numeric>Tutar</Th>
          <Th>
            <span className="sr-only">Sil</span>
          </Th>
        </tr>
      </thead>
      <tbody>
        {rows.map((r, i) => (
          <Tr key={r}>
            <Td>{i + 1}</Td>
            <Td>{r}</Td>
            <Td numeric>10,00</Td>
            <Td>
              <button type="button">x</button>
            </Td>
          </Tr>
        ))}
        <Tr>
          <Td colSpan={2}>Toplam</Td>
          <Td numeric>20,00</Td>
        </Tr>
      </tbody>
    </Table>
  );
}

const marks = (cell: HTMLElement) => [cell.dataset.part, cell.dataset.label];

describe("Table", () => {
  it("tells each cell its heading, also for rows added later", () => {
    const { rerender } = render(<Lines rows={["Çimento"]} />);
    rerender(<Lines rows={["Çimento", "Demir"]} />);
    const cells = screen.getAllByRole("cell");
    expect(cells.slice(4, 8).map(marks)).toEqual([
      ["index", "#"],
      ["title", "Malzeme"],
      ["value", "Tutar"],
      ["value", ""],
    ]);
    // A cell over two columns: the next one still gets its own heading.
    expect(marks(cells.at(-1)!)).toEqual(["value", "Tutar"]);
    expect(screen.getAllByRole("row")).toHaveLength(4);
  });
});
