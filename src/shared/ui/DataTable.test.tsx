import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { DataTable, type Column } from "./DataTable";

interface Row { id: string; name: string; n: number }
const rows: Row[] = Array.from({ length: 12 }, (_, i) => ({ id: `r${i}`, name: `row-${String(i).padStart(2, "0")}`, n: i }));
const columns: Column<Row>[] = [
  { id: "name", header: "Name", cell: (r) => r.name, sortValue: (r) => r.name },
  { id: "n", header: "Count", align: "right", cell: (r) => r.n, sortValue: (r) => r.n },
];
const names = () => screen.getAllByRole("row").slice(1).map((r) => within(r).getAllByRole("cell")[0]?.textContent);

describe("DataTable", () => {
  it("sorts by a column, toggles direction and exposes aria-sort", async () => {
    render(<DataTable columns={columns} rows={rows} rowKey={(r) => r.id} caption="Test rows" pageSize={5} defaultSort={{ columnId: "n", direction: "desc" }} />);
    expect(names()[0]).toBe("row-11");
    expect(screen.getByRole("columnheader", { name: /Count/ })).toHaveAttribute("aria-sort", "descending");
    await userEvent.click(screen.getByRole("button", { name: /Count/ }));
    expect(names()[0]).toBe("row-00");
    expect(screen.getByRole("columnheader", { name: /Count/ })).toHaveAttribute("aria-sort", "ascending");
    expect(screen.getByRole("columnheader", { name: /Name/ })).toHaveAttribute("aria-sort", "none");
  });

  it("paginates", async () => {
    render(<DataTable columns={columns} rows={rows} rowKey={(r) => r.id} caption="Test rows" pageSize={5} defaultSort={{ columnId: "n", direction: "asc" }} />);
    expect(screen.getByText("1–5 of 12")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Next page" }));
    expect(screen.getByText("6–10 of 12")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous page" })).toBeEnabled();
  });

  it("activates a row with Enter and renders the empty slot with no rows", async () => {
    const onActivate = vi.fn();
    const { rerender } = render(<DataTable columns={columns} rows={rows.slice(0, 2)} rowKey={(r) => r.id} caption="Test rows" onRowActivate={onActivate} />);
    screen.getAllByRole("row")[1]?.focus();
    await userEvent.keyboard("{Enter}");
    expect(onActivate).toHaveBeenCalledTimes(1);
    rerender(<DataTable columns={columns} rows={[]} rowKey={(r) => r.id} caption="Test rows" empty={<p>Nothing here</p>} />);
    expect(screen.getByText("Nothing here")).toBeInTheDocument();
  });
});
