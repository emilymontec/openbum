import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// Con `globals: false`, Testing Library no registra la limpieza automática del DOM.
// Se registra explícitamente para aislar cada prueba.
afterEach(() => {
  cleanup();
});
