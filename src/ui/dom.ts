/** Tiny element builder. `text` is always set as text, never parsed as HTML. */
export function el<K extends keyof HTMLElementTagNameMap>(
  tag: K, cls = '', opts: { text?: string; parent?: Element; attrs?: Record<string, string> } = {}, ...children: Node[]
): HTMLElementTagNameMap[K] {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (opts.text !== undefined) e.textContent = opts.text;
  for (const [k, v] of Object.entries(opts.attrs ?? {})) e.setAttribute(k, v);
  e.append(...children);
  opts.parent?.append(e);
  return e;
}

/** Static, trusted SVG markup only. */
export function svg(markup: string): SVGSVGElement {
  const t = document.createElement('template');
  t.innerHTML = markup.trim();
  return t.content.firstElementChild as SVGSVGElement;
}

const GLYPH: Record<string, string> = {
  'first-blood': '<path d="M32 15c7 10 11 15 11 21a11 11 0 0 1-22 0c0-6 4-11 11-21z" fill="#c3201a"/>',
  'aerial-ace': '<path d="M12 36 52 18 38 47l-7-9z" fill="#1f4fa3"/><path d="m31 38 21-20-24 17z" fill="#49d9e2"/>',
  'time-bender': '<circle cx="32" cy="32" r="14" fill="none" stroke="#1f4fa3" stroke-width="4"/><path d="M32 22v10l7 5" fill="none" stroke="#c3201a" stroke-width="4"/>',
  demolitionist: '<path d="m32 14 4 11 11-5-5 11 9 4-11 3 4 11-10-6-7 9-1-12-13 1 10-8-6-10 12 3z" fill="#c3201a"/>',
  streaker: '<path d="M35 13 20 35h10l-3 17 17-24H33z" fill="#c3201a"/>',
};

export function medalIcon(id: string): SVGSVGElement {
  return svg(`<svg viewBox="0 0 64 64" aria-hidden="true"><path d="M32 3 57 17v30L32 61 7 47V17z" fill="#1f4fa3"/><path d="M32 8 52.500 19.500v25L32 56 11.500 44.500v-25z" fill="#f6c628"/>${GLYPH[id] ?? ''}</svg>`);
}
