import { Button } from "@/components/ui/button";
import { FormRow } from "@/components/ui/form-row";
import { Icon } from "@/components/ui/icon";
import {
  Popover,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Select } from "@/components/ui/select";
import {
  ImageModelRows,
  type Picker,
} from "@/features/request/ImageModelPicker";
import {
  SETTING_LABELS,
  type ImagePicks,
  type Offered,
} from "@/features/request/lib/design";
import { choiceLabel } from "@/features/request/lib/models";
import { qualityLabel } from "@/features/request/lib/resolve";
import { dimensions } from "@/lib/format";

// In a list, what leaves the choice to the agent.
const AGENT_CHOICE = "agent";
const BY_SIZE = "Set by the size";
// The values that say what they are of on their own.
const PLAIN = ["aspect_ratio", "resolution", "background"];

type Picked = {
  model: Picker;
  offered: Offered;
  /** What is picked, of what is offered. */
  picks: ImagePicks;
  onPick: (change: Partial<ImagePicks>) => void;
};

/**
 * What the agent makes its images with: the provider, the image model, and what it is told to pass to its calls. Only
 * what the image model takes at that provider shows.
 */
export function ImageRows({ model, offered, picks, onPick }: Picked) {
  return (
    <>
      <ImageModelRows {...model} />
      {offered.sizes.length > 0 && (
        <FormRow label="Size">
          <Select
            label="Size"
            value={picks.size?.join("x") ?? AGENT_CHOICE}
            onChange={(picked) =>
              onPick({
                size:
                  offered.sizes.find((each) => each.size.join("x") === picked)
                    ?.size ?? null,
              })
            }
            items={[
              { value: AGENT_CHOICE, label: "Agent's choice" },
              ...offered.sizes.map((each) => ({
                value: each.size.join("x"),
                label: each.label,
                aside: dimensions(...each.size),
              })),
            ]}
          />
        </FormRow>
      )}
      {offered.settings.map(([name, values]) => {
        const off =
          picks.size && (name === "aspect_ratio" || name === "resolution")
            ? BY_SIZE
            : undefined;
        const label = SETTING_LABELS[name];
        return (
          <FormRow key={name} label={label} off={off}>
            <Select
              label={label}
              value={picks[name] ?? AGENT_CHOICE}
              disabled={off !== undefined}
              onChange={(picked) =>
                onPick({ [name]: picked === AGENT_CHOICE ? null : picked })
              }
              items={[
                { value: AGENT_CHOICE, label: "Agent's choice" },
                ...values.map((value) => ({
                  value,
                  label: qualityLabel(value),
                })),
              ]}
            />
          </FormRow>
        );
      })}
    </>
  );
}

/** What is picked, in a few words. */
function summary({ model, offered, picks }: Picked): string {
  const { size } = picks;
  return [
    choiceLabel(model.value, model.methods),
    ...(size ? [dimensions(...size)] : []),
    ...offered.settings.flatMap(([name]) => {
      const value = picks[name];
      if (value === null) {
        return [];
      }
      return PLAIN.includes(name)
        ? [value]
        : [`${SETTING_LABELS[name].toLowerCase()} ${value}`];
    }),
  ].join(", ");
}

/** `ImageRows` for the next message to an image's agent, behind a button that says what is picked. */
export function ImagePicker({
  onReset,
  ...picked
}: Picked & {
  /** Leave the provider, the image model, and every setting as they are when nothing is picked. */
  onReset: () => void;
}) {
  const said = summary(picked);
  return (
    <Popover>
      <PopoverTrigger
        render={
          <Button
            size="sm"
            aria-label={`Image settings: ${said}`}
            title={said}
            className="min-w-0 shrink"
          />
        }
      >
        <Icon name="sliders" />
        <span className="truncate">{said}</span>
      </PopoverTrigger>
      <PopoverContent
        side="top"
        align="start"
        label="Image settings"
        className="flex w-84 flex-col gap-2 p-3"
      >
        <ImageRows {...picked} />
        <Button size="sm" className="-ml-2 self-start" onClick={onReset}>
          Reset
        </Button>
      </PopoverContent>
    </Popover>
  );
}
