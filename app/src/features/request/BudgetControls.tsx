import { useState } from "react";

import type { AppSvgRequest } from "@/api/types";
import { updateAppState } from "@/app/state";
import { Button } from "@/components/ui/button";
import { FormRow } from "@/components/ui/form-row";
import { Icon } from "@/components/ui/icon";
import { NumberField } from "@/components/ui/number-field";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Select } from "@/components/ui/select";
import { CANVASES, type Budgets } from "@/features/request/lib/drawing";
import { dimensions } from "@/lib/format";

const MATCH = "match";
const CUSTOM = "custom";
const FIXED = "fixed";
const KB = 1024;
const MINUTE = 60;
const FIXED_CANVAS =
  "A drawing keeps its canvas. Ask for another in a message.";

function updateSvg(change: Partial<AppSvgRequest>) {
  updateAppState((current) => ({
    ...current,
    svg: { ...current.svg, ...change },
  }));
}

function same(a: [number, number], b: [number, number] | null): boolean {
  return b !== null && a[0] === b[0] && a[1] === b[1];
}

function scaled(number: number | null, scale: number): string {
  return number === null
    ? ""
    : String(Math.round((number / scale) * 100) / 100);
}

export type BudgetProps = {
  budgets: Budgets;
  /** Whether the canvas is the drawing's own, which a message can ask to change. */
  fixed: boolean;
  /** The size of the image a new drawing is made from, which it can match; null when there is none. */
  match: [number, number] | null;
  /** In seconds; null for no limit. */
  timeout: number | null;
  onChange: (change: Partial<Budgets>) => void;
};

/** What the drawing is held to, as rows of a form. The agent is told, and the drawing is measured against it. */
export function BudgetRows({
  budgets,
  fixed,
  match,
  timeout,
  onChange,
}: BudgetProps) {
  const [custom, setCustom] = useState(false);
  const preset = CANVASES.find(({ size }) => same(size, budgets.canvas));
  const choice = fixed
    ? FIXED
    : custom
      ? CUSTOM
      : match && same(budgets.canvas, match)
        ? MATCH
        : preset
          ? preset.size.join("x")
          : CUSTOM;
  const [width, height] = budgets.canvas;
  return (
    <>
      <FormRow label="Canvas" off={fixed ? FIXED_CANVAS : undefined}>
        <Select
          label="Canvas"
          value={choice}
          disabled={fixed}
          onChange={(value) => {
            setCustom(value === CUSTOM);
            if (value === MATCH && match) {
              onChange({ canvas: match });
            }
            const found = CANVASES.find(({ size }) => size.join("x") === value);
            if (found) {
              onChange({ canvas: found.size });
            }
          }}
          items={
            fixed
              ? [{ value: FIXED, label: dimensions(width, height) }]
              : [
                  ...(match
                    ? [
                        {
                          value: MATCH,
                          label: "Match source",
                          aside: dimensions(match[0], match[1]),
                        },
                      ]
                    : []),
                  ...CANVASES.map(({ label, size }) => ({
                    value: size.join("x"),
                    label,
                    aside: dimensions(size[0], size[1]),
                  })),
                  { value: CUSTOM, label: "Custom" },
                ]
          }
        />
      </FormRow>
      {choice === CUSTOM && (
        <FormRow label="">
          <NumberField
            label="Width"
            value={width}
            unit="w"
            onChange={(value) =>
              value !== null && onChange({ canvas: [value, height] })
            }
          />
          <NumberField
            label="Height"
            value={height}
            unit="h"
            onChange={(value) =>
              value !== null && onChange({ canvas: [width, value] })
            }
          />
        </FormRow>
      )}
      <FormRow label="File size">
        <NumberField
          label="File size"
          value={budgets.max_bytes}
          unit="KB"
          scale={KB}
          empty="No limit"
          onChange={(max_bytes) => onChange({ max_bytes })}
        />
      </FormRow>
      <FormRow label="Time limit">
        <NumberField
          label="Time limit"
          value={timeout}
          unit="min"
          scale={MINUTE}
          empty="No limit"
          onChange={(timeout_seconds) => updateSvg({ timeout_seconds })}
        />
      </FormRow>
    </>
  );
}

/** The budgets of a drawing already made, in a popover from the message box, with the limits set beside its name. */
export function BudgetPicker(props: BudgetProps) {
  const { budgets, timeout } = props;
  const limits = [
    budgets.max_bytes !== null && `${scaled(budgets.max_bytes, KB)} KB`,
    timeout !== null && `${scaled(timeout, MINUTE)} min`,
  ].filter(Boolean);
  return (
    <Popover>
      <PopoverTrigger
        render={<Button size="sm" variant="ghost" className="min-w-0" />}
      >
        <Icon name="sliders" />
        Budget
        {limits.length > 0 && (
          <span className="truncate text-ink-muted">{limits.join(", ")}</span>
        )}
      </PopoverTrigger>
      <PopoverContent
        label="Budget"
        side="top"
        align="start"
        className="flex w-80 flex-col gap-2 p-3"
      >
        <BudgetRows {...props} />
      </PopoverContent>
    </Popover>
  );
}
