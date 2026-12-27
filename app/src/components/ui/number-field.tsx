import { useState } from "react";

import { Icon } from "@/components/ui/icon";
import { Tooltip } from "@/components/ui/tooltip";

function scaled(number: number | null, scale: number): string {
  return number === null
    ? ""
    : String(Math.round((number / scale) * 100) / 100);
}

/**
 * A positive number typed in `unit`, which is `scale` of what it stands for; left empty, it is null. What was typed
 * stays as typed while it says the same number, so a half-typed one such as `2.` is not rewritten.
 */
export function NumberField({
  label,
  value,
  unit,
  scale = 1,
  empty,
  onChange,
}: {
  label: string;
  value: number | null;
  unit?: string;
  scale?: number;
  /** What an empty field means, shown in it and on the button that empties it; without one, it takes no empty value. */
  empty?: string;
  onChange: (value: number | null) => void;
}) {
  const asText = (number: number | null) => scaled(number, scale);
  const parse = (typed: string): number | null | undefined => {
    if (typed.trim() === "") {
      return empty === undefined ? undefined : null;
    }
    const number = Number(typed);
    return number > 0 ? Math.max(1, Math.round(number * scale)) : undefined;
  };
  const [typed, setTyped] = useState(asText(value));
  const [last, setLast] = useState(value);
  if (value !== last) {
    setLast(value);
    if (parse(typed) !== value) {
      setTyped(asText(value));
    }
  }
  const invalid = parse(typed) === undefined;
  return (
    <label className="flex h-7 min-w-0 flex-1 items-center gap-1 rounded-sm border border-line-control bg-field px-2 focus-within:border-ink focus-within:bg-panel focus-within:focus-ring has-aria-invalid:border-danger">
      <input
        aria-label={label}
        aria-invalid={invalid || undefined}
        inputMode="decimal"
        autoComplete="off"
        placeholder={empty}
        value={typed}
        onChange={(event) => {
          setTyped(event.target.value);
          const parsed = parse(event.target.value);
          if (parsed !== undefined) {
            onChange(parsed);
          }
        }}
        className="w-full min-w-0 bg-transparent mono-value text-ink outline-none placeholder:font-sans placeholder:text-ink-muted"
      />
      {unit && (
        <span className="shrink-0 mono-value text-ink-muted">{unit}</span>
      )}
      {empty !== undefined && typed !== "" && (
        <Tooltip content={empty}>
          <button
            type="button"
            aria-label={`${empty} for ${label.toLowerCase()}`}
            onClick={() => {
              setTyped("");
              onChange(null);
            }}
            className="-mr-1 grid size-5 shrink-0 cursor-default place-items-center rounded-sm text-ink-muted hover:bg-hover hover:text-ink focus-visible:focus-ring focus-visible:outline-none"
          >
            <Icon name="close" />
          </button>
        </Tooltip>
      )}
    </label>
  );
}
