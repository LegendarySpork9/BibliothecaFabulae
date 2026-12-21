import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it } from "vitest";
import { Home } from "lucide-react";

import { SidebarLink } from "./SidebarLink";

function renderLink(props: { collapsed?: boolean; to?: string }) {
  return render(
    <MemoryRouter initialEntries={[props.to ?? "/"]}>
      <SidebarLink
        to={props.to ?? "/"}
        icon={Home}
        label="Dashboard"
        collapsed={props.collapsed ?? false}
      />
    </MemoryRouter>
  );
}

describe("SidebarLink", () => {
  it("renders the label when not collapsed", () => {
    renderLink({ collapsed: false });

    expect(screen.getByText("Dashboard")).toBeInTheDocument();
  });

  it("hides the label when collapsed", () => {
    renderLink({ collapsed: true });

    expect(screen.queryByText("Dashboard")).not.toBeInTheDocument();
  });

  it("renders a link pointing to the given route", () => {
    renderLink({ to: "/fics" });

    const link = screen.getByRole("link");
    expect(link).toHaveAttribute("href", "/fics");
  });
});
