import type {
  ImageMethods,
  ImageModelChoice,
  ImageProvider,
} from "@/api/types";
import { FormRow } from "@/components/ui/form-row";
import { Select, type SelectItem } from "@/components/ui/select";
import {
  choiceLabel,
  modelsOf,
  PROVIDERS,
} from "@/features/request/lib/models";
import { openKeyDialog, useKey } from "@/features/settings/lib/key";
import { methodLabel } from "@/lib/format";

// In the list of providers, opens the dialog about the key rather than picking one.
const SET_KEY = "set-openai-key";
// In the agent's list, leaves the pick to the order in Settings.
const DEFAULT = "default";

/** The image providers a request can go to, greyed out until each is set up. */
function providerItems(methods: ImageMethods): SelectItem<string>[] {
  return PROVIDERS.map((provider) => ({
    value: provider,
    label: methodLabel(provider),
    disabled: methods[provider].ready
      ? undefined
      : (methods[provider].problem ?? "Not set up"),
  }));
}

/**
 * What leaving the image model to the order in Settings comes to, for a picker that offers it: whether it is left to
 * the order, and a way to leave it.
 */
export type ByDefault = { picked: boolean; onPick: () => void };

export type Picker = {
  /** Where a request goes now. */
  value: ImageModelChoice;
  /** Pick a provider, which keeps the model picked where the provider has it too. */
  onProvider: (provider: ImageProvider) => void;
  onModel: (model: string) => void;
  methods: ImageMethods;
  byDefault?: ByDefault;
};

/** The image provider and the image model a request goes to, as rows of a form. */
export function ImageModelRows({
  value,
  onProvider,
  onModel,
  methods,
  byDefault,
}: Picker) {
  const key = useKey();
  const models = modelsOf(value.provider, methods);
  return (
    <>
      <FormRow label="Provider">
        <Select
          label="Image provider"
          value={byDefault?.picked ? DEFAULT : value.provider}
          onChange={(picked) =>
            picked === SET_KEY
              ? openKeyDialog()
              : picked === DEFAULT
                ? byDefault?.onPick()
                : onProvider(picked as ImageProvider)
          }
          items={[
            ...(byDefault
              ? [
                  {
                    value: DEFAULT,
                    label: "Default",
                    aside: choiceLabel(value, methods),
                  },
                ]
              : []),
            ...providerItems(methods),
            // Where the person looks when OpenAI is greyed out for want of a key.
            ...(key.status?.source === null
              ? [{ value: SET_KEY, label: "Set OpenAI API key..." }]
              : []),
          ]}
        />
      </FormRow>
      {models.length > 0 && (
        <FormRow label="Model">
          <Select
            label="Image model"
            value={value.model ?? ""}
            onChange={onModel}
            items={models.map(({ id, label }) => ({ value: id, label }))}
          />
        </FormRow>
      )}
    </>
  );
}
