export function requirePart<ElementType extends Element = HTMLElement>(root: ParentNode, name: string): ElementType {
  const element = root.querySelector<ElementType>(`[data-part="${name}"]`);
  if (!element) {
    throw new Error(`Missing element with data-part="${name}"`);
  }
  return element;
}

export function requireParts<ElementType extends Element = HTMLElement>(root: ParentNode, name: string): ElementType[] {
  const elements = [...root.querySelectorAll<ElementType>(`[data-part="${name}"]`)];
  if (elements.length === 0) {
    throw new Error(`Missing elements with data-part="${name}"`);
  }
  return elements;
}
