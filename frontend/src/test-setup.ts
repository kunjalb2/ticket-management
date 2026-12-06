import "@testing-library/jest-dom/vitest";

// jsdom does not implement layout; dnd-kit's keyboard sensor calls
// scrollIntoView on drag start. Provide a no-op polyfill.
if (typeof Element !== "undefined" && !Element.prototype.scrollIntoView) {
  Element.prototype.scrollIntoView = () => {};
}
