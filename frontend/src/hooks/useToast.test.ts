import { describe, expect, it } from "vitest";

import { useToast } from "./useToast";

describe("useToast", () => {
  it("exports useToast as a function", () => {
    expect(typeof useToast).toBe("function");
  });
});
