import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiClient } from "./apiClient";

function fakeResponse(
  body: string,
  status: number,
  ok: boolean,
  headers: Record<string, string> = {},
): Response {
  return {
    ok,
    status,
    headers: {
      get: (name: string) => headers[name.toLowerCase()] ?? null,
    },
    text: async () => body,
  } as unknown as Response;
}

function createClient() {
  return new ApiClient({ baseUrl: "http://127.0.0.1:8000/api/v1", timeoutMs: 5000 });
}

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("ApiClient", () => {
  it("parsea el sobre de error del contrato y expone código, mensaje y request_id", async () => {
    const envelope = {
      error: {
        code: "NODE_UNAVAILABLE",
        message: "El nodo indicado no está disponible",
        details: { node_id: "n-1", state: "offline" },
        request_id: "rid-1",
      },
    };
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(fakeResponse(JSON.stringify(envelope), 503, false)),
    );

    const client = createClient();

    await expect(client.get("/nodes")).rejects.toMatchObject({
      code: "NODE_UNAVAILABLE",
      message: "El nodo indicado no está disponible",
      httpStatus: 503,
      requestId: "rid-1",
      details: { node_id: "n-1", state: "offline" },
    });
  });

  it("registra un error de red como NETWORK_ERROR sin código HTTP", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));

    const client = createClient();

    try {
      await client.get("/health");
      throw new Error("La petición debía fallar");
    } catch (error) {
      expect(error).toMatchObject({ code: "NETWORK_ERROR", httpStatus: 0 });
      expect((error as { isNetworkError: boolean }).isNetworkError).toBe(true);
    }
  });

  it("devuelve el cuerpo JSON en respuestas correctas y añade X-Request-Id", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValue(fakeResponse(JSON.stringify({ status: "ok", version: "0.1.0" }), 200, true));
    vi.stubGlobal("fetch", fetchMock);

    const client = createClient();
    const result = await client.get<{ status: string }>("/health");

    expect(result).toEqual({ status: "ok", version: "0.1.0" });
    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = init.headers as Record<string, string>;
    expect(headers["X-Request-Id"]).toBeTruthy();
    expect(headers["Idempotency-Key"]).toBeUndefined();
  });

  it("envía la cabecera Idempotency-Key en las peticiones POST", async () => {
    const fetchMock = vi.fn().mockResolvedValue(fakeResponse(JSON.stringify({ id: "s-1" }), 201, true));
    vi.stubGlobal("fetch", fetchMock);

    const client = createClient();
    await client.post("/stories", { title: "Mi AU" }, { idempotencyKey: "idem-1" });

    const [, init] = fetchMock.mock.calls[0] as [string, RequestInit];
    const headers = init.headers as Record<string, string>;
    expect(headers["Idempotency-Key"]).toBe("idem-1");
    expect(init.method).toBe("POST");
  });
});
