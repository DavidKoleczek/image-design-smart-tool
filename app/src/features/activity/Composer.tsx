import { useState, type ReactNode } from "react";

import { ExpandableThumb, ImageViewer } from "@/components/ImageViewer";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { LoadingMark } from "@/components/ui/loading-mark";
import { Tooltip } from "@/components/ui/tooltip";
import { MarkChip } from "@/features/activity/Message";
import type { Mark } from "@/features/canvas/lib/marks";
import {
  viewedReference,
  type Reference,
} from "@/features/references/lib/store";
import { cn } from "@/lib/utils";

/**
 * Where a message to an agent is written: the marks that go with it as chips, the references, each showing large once
 * clicked, the text, and under it what the message is sent with. Enter sends, and image files dropped on it become
 * references.
 */
export function Composer({
  label,
  placeholder,
  value,
  onChange,
  marks,
  references,
  onRemoveMark,
  onRemoveReference,
  onAttach,
  onFiles,
  onSend,
  sending,
  blocked,
  sendLabel,
  children,
}: {
  /** What the text field is for, read out for it. */
  label: string;
  placeholder: string;
  value: string;
  onChange: (value: string) => void;
  marks: Mark[];
  references: Reference[];
  onRemoveMark: (id: number) => void;
  onRemoveReference: (id: string) => void;
  /** Open what references are picked from. */
  onAttach: () => void;
  /** Image files dropped on the box. */
  onFiles: (transfer: DataTransfer) => void;
  onSend: () => void;
  sending: boolean;
  /** Why the message cannot be sent now; null when it can. */
  blocked: string | null;
  sendLabel: string;
  /** What the message is sent with, between Attach and Send. */
  children?: ReactNode;
}) {
  const [over, setOver] = useState(false);
  const [shown, setShown] = useState<string | null>(null);
  return (
    <div
      onDragOver={(event) => {
        event.preventDefault();
        setOver(true);
      }}
      onDragLeave={() => setOver(false)}
      onDrop={(event) => {
        event.preventDefault();
        setOver(false);
        onFiles(event.dataTransfer);
      }}
      className={cn(
        "flex flex-col gap-2 rounded-md border border-line-control bg-field p-2 focus-within:border-ink focus-within:bg-panel",
        over && "outline-1 outline-offset-2 outline-accent-ink outline-dashed",
      )}
    >
      {marks.length > 0 && (
        <div className="flex flex-wrap gap-1">
          {marks.map((mark) => (
            <MarkChip
              key={mark.id}
              chip={{
                kind: "mark",
                number: mark.id,
                color: mark.color,
                shape: mark.shape,
                note: mark.note.trim(),
              }}
            >
              <button
                type="button"
                aria-label={`Remove mark ${mark.id}`}
                onClick={() => onRemoveMark(mark.id)}
                className="-mr-1 grid size-4 shrink-0 cursor-default place-items-center rounded-sm text-ink-muted hover:bg-hover hover:text-ink focus-visible:focus-ring focus-visible:outline-none"
              >
                <Icon name="close" />
              </button>
            </MarkChip>
          ))}
        </div>
      )}
      {references.length > 0 && (
        <div className="flex flex-wrap gap-2 pt-1">
          {references.map((reference) => (
            <span key={reference.id} className="relative">
              <ExpandableThumb
                path={reference.path}
                thumb={reference.thumb}
                label={reference.name}
                onExpand={() => setShown(viewedReference(reference).path)}
                className="size-16"
              >
                {reference.state !== "ready" && (
                  <span className="absolute bottom-0.5 left-0.5 grid size-5 place-items-center rounded-sm bg-panel/90">
                    {reference.state === "uploading" ? (
                      <LoadingMark size={12} />
                    ) : (
                      <Icon
                        name="warning"
                        label="Not added"
                        className="text-danger"
                      />
                    )}
                  </span>
                )}
              </ExpandableThumb>
              <button
                type="button"
                aria-label={`Remove ${reference.name}`}
                onClick={() => onRemoveReference(reference.id)}
                className="absolute -top-1 -right-1 grid size-5 cursor-default place-items-center rounded-sm border border-line bg-panel text-ink-muted hover:text-ink focus-visible:focus-ring focus-visible:outline-none"
              >
                <Icon name="close" />
              </button>
            </span>
          ))}
        </div>
      )}
      <ImageViewer
        items={references.map(viewedReference)}
        path={shown}
        onShow={setShown}
      />
      <textarea
        aria-label={label}
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={(event) => {
          if (event.key === "Enter" && !event.shiftKey) {
            event.preventDefault();
            onSend();
          }
        }}
        placeholder={placeholder}
        className="block field-sizing-content max-h-60 min-h-12 w-full resize-none bg-transparent text-body text-ink outline-none placeholder:text-ink-muted"
      />
      <div className="flex items-end gap-1">
        <div className="flex min-w-0 flex-1 flex-wrap items-center gap-1">
          <Tooltip content="Add references" side="top">
            <Button
              size="sm"
              icon
              variant="ghost"
              aria-label="Add references"
              onClick={onAttach}
            >
              <Icon name="attach" />
            </Button>
          </Tooltip>
          {children}
        </div>
        <span title={blocked ?? undefined}>
          <Button
            variant="primary"
            size="sm"
            icon
            aria-label={sendLabel}
            disabled={blocked !== null || sending}
            onClick={onSend}
          >
            {sending ? <LoadingMark /> : <Icon name="send" />}
          </Button>
        </span>
      </div>
    </div>
  );
}
