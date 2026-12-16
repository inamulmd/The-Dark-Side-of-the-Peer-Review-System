import { afterEach, expect, it, vi } from "vitest";
import { api, initials } from "../../lib/api";

afterEach(() => vi.unstubAllGlobals());

it("keeps initials readable for long and Unicode names", () => {
  expect(initials("  Ana   Singh Patel ")).toBe("AS");
  expect(initials("李 华")).toBe("李华");
});

it("handles unauthenticated responses without rendering server HTML", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(new Response("<html>private</html>", { status: 401 })),
  );
  await expect(api("/auth/me")).rejects.toMatchObject({
    status: 401,
    message: "The service is unavailable. Check the API and try again.",
  });
});
