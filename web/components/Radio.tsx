import type { ReactNode } from "react";

/** One choice in a group: a real radio button laid over its card or chip, so arrow keys and screen readers work. */
export function Radio({ name, checked, onSelect, className = "option", children, testId }: {
  name: string; checked: boolean; onSelect: () => void; className?: "option" | "chip"; children: ReactNode; testId?: string;
}) {
  return (
    <label className={className} data-testid={testId}>
      <input type="radio" name={name} checked={checked} onChange={onSelect} />
      {children}
    </label>
  );
}
