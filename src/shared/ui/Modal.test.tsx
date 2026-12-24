import { useState } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Modal } from "./Modal";

function Harness({ onClose }: { onClose?: () => void }) {
  const [open, setOpen] = useState(false);
  return (
    <div id="root">
      <button onClick={() => setOpen(true)}>Open</button>
      <Modal open={open} onClose={() => (setOpen(false), onClose?.())} title="Edit thing" description="Be careful" footer={<button>Save</button>}>
        <input aria-label="Name" />
      </Modal>
    </div>
  );
}

describe("Modal", () => {
  it("is a labelled dialog, moves focus in, traps Tab, closes on Escape and restores focus", async () => {
    const onClose = vi.fn();
    render(<Harness onClose={onClose} />);
    const trigger = screen.getByRole("button", { name: "Open" });
    await userEvent.click(trigger);

    const dialog = screen.getByRole("dialog", { name: "Edit thing" });
    expect(dialog).toHaveAttribute("aria-modal", "true");
    expect(dialog).toHaveAccessibleDescription("Be careful");
    expect(dialog).toContainElement(document.activeElement as HTMLElement);
    expect(document.getElementById("root")).toHaveAttribute("inert");

    for (let i = 0; i < 6; i++) await userEvent.tab();
    expect(dialog).toContainElement(document.activeElement as HTMLElement);

    await userEvent.keyboard("{Escape}");
    expect(onClose).toHaveBeenCalled();
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(document.getElementById("root")).not.toHaveAttribute("inert");
    expect(trigger).toHaveFocus();
  });
});
