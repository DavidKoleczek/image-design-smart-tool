import { useState, type ClipboardEvent, type ReactNode } from "react";

import type { ImageListing } from "@/api/types";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/field";
import { LoadingMark } from "@/components/ui/loading-mark";
import { Notice } from "@/components/ui/notice";
import { Section } from "@/components/ui/section";
import { References } from "@/features/references/References";
import {
  addFiles,
  imageFiles,
  type Reference,
} from "@/features/references/lib/store";
import { PromptPicker } from "@/features/request/PromptPicker";
import type { EarlierPrompt } from "@/features/request/lib/prompts";
import type { Problem } from "@/features/request/lib/validate";

/** Shared new-item form shell for agent-driven creation (images and SVG drawings). */
export function NewAgentForm({
  draftKey,
  header,
  prompt,
  onPromptChange,
  placeholder,
  prompts,
  references,
  firstReference = 1,
  listing,
  source,
  edited,
  failure,
  onDismissFailure,
  onError,
  problem,
  sending,
  onSubmit,
  children,
}: {
  draftKey: string;
  header: ReactNode;
  prompt: string;
  onPromptChange: (value: string) => void;
  placeholder: string;
  prompts: EarlierPrompt[];
  references: Reference[];
  firstReference?: number;
  listing: ImageListing | null;
  source: string | null;
  edited: string | null;
  failure: string | null;
  onDismissFailure: () => void;
  onError: (message: string) => void;
  problem: Problem | null;
  sending: boolean;
  onSubmit: () => void;
  children?: ReactNode;
}) {
  const [open, setOpen] = useState({ prompt: true, references: true });

  const pasted = (event: ClipboardEvent) => {
    const files = imageFiles(event.clipboardData);
    if (files.length > 0) {
      event.preventDefault();
      addFiles(draftKey, files, Infinity);
    }
  };

  const notes = (failure || (problem && !problem.quiet)) && (
    <>
      {failure && <Notice onDismiss={onDismissFailure}>{failure}</Notice>}
      {problem && !problem.quiet && (
        <Notice tone="neutral" icon="warning" title={problem.title}>
          {problem.text}
        </Notice>
      )}
    </>
  );

  return (
    <div
      className="flex min-h-0 flex-1 flex-col"
      onPaste={pasted}
      onKeyDown={(event) => {
        if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
          event.preventDefault();
          onSubmit();
        }
      }}
    >
      <div className="min-h-0 flex-1 overflow-y-auto">
        {header}
        <Section
          title="Prompt"
          open={open.prompt}
          onOpenChange={(promptOpen) =>
            setOpen({ ...open, prompt: promptOpen })
          }
          aside={
            <PromptPicker
              editing={false}
              prompts={prompts}
              current={prompt}
              onPick={onPromptChange}
            />
          }
        >
          <Textarea
            aria-label="Prompt"
            value={prompt}
            onChange={(event) => onPromptChange(event.target.value)}
            placeholder={placeholder}
            className="block field-sizing-content max-h-80 min-h-19 resize-none"
          />
        </Section>
        <References
          open={open.references}
          onOpenChange={(shown) => setOpen({ ...open, references: shown })}
          target={draftKey}
          references={references}
          room={Infinity}
          full={null}
          first={firstReference}
          noun="reference"
          listing={listing}
          source={source}
          edited={edited}
          onError={onError}
        />
        {children}
      </div>
      <footer className="shrink-0 border-t border-line bg-panel">
        {notes && (
          <div className="flex flex-col gap-2 px-3 pt-2.5">{notes}</div>
        )}
        <div className="flex px-3 pt-2.5 pb-3">
          <span
            title={problem?.title ?? problem?.text}
            className="flex min-w-0 flex-1"
          >
            <Button
              variant="primary"
              size="lg"
              className="flex-1"
              disabled={problem !== null || sending}
              onClick={onSubmit}
            >
              {sending && <LoadingMark />}
              {sending ? "Starting" : "Generate"}
            </Button>
          </span>
        </div>
      </footer>
    </div>
  );
}
