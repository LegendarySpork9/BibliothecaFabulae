import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { SearchBar } from "./SearchBar";

describe("SearchBar", () => {
  it("renders the search input with default placeholder", () => {
    render(<SearchBar onSearch={vi.fn()} />);

    expect(
      screen.getByPlaceholderText("Search fic content...")
    ).toBeInTheDocument();
  });

  it("renders with a custom placeholder", () => {
    render(<SearchBar onSearch={vi.fn()} placeholder="Find something..." />);

    expect(
      screen.getByPlaceholderText("Find something...")
    ).toBeInTheDocument();
  });

  it("renders the Search button", () => {
    render(<SearchBar onSearch={vi.fn()} />);

    expect(screen.getByText("Search")).toBeInTheDocument();
  });
});
