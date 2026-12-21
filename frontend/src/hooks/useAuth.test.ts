import { describe, expect, it } from "vitest";

import { useAuth } from "./useAuth";

describe("useAuth", () => {
  it("exports useAuth as a function", () => {
    expect(typeof useAuth).toBe("function");
  });
});
