import { useState, type ClipboardEvent, type ReactNode } from "react";

import type { ImageListing, ImageMethods, ImageSummary } from "@/api/types";
import { Notice } from "@/components/ui/notice";
import { Switch } from "@/components/ui/switch";
import { Composer } from "@/features/activity/Composer";
import { LiveStrip } from "@/features/activity/RunParts";
import { Thread } from "@/features/activity/Thread";
import type { Call, ImageCall, Run } from "@/features/activity/lib/threadTypes";
import { removeMark } from "@/features/canvas/lib/canvas";
import type { Mark } from "@/features/canvas/lib/marks";
import { ReferenceLibrary } from "@/features/references/ReferenceLibrary";
import {
  addFiles,
  imageFiles,
  removeReference,
  type Reference,
} from "@/features/references/lib/store";
import { AgentPicker, type Picks } from "@/features/request/AgentPicker";
import type { Agent } from "@/features/request/lib/drawing";
import { setResume, type Session } from "@/features/request/lib/sessions";
import type { Problem } from "@/features/request/lib/validate";

/** Shared conversation shell for an existing image or SVG drawing: thread, live strip, composer, and references. */
export function AgentConversation({
  draftKey,
  image,
  listing,
  runs,
  agentLabel,
  viewing,
  onView,
  renderCall,
  onOpenVersion,
  header,
  live,
  failure,
  onDismissFailure,
  problem,
  footerBanner,
  composerLabel,
  placeholder,
  message,
  onMessageChange,
  marks,
  references,
  edited,
  sending,
  sendLabel,
  onSend,
  agent,
  picks,
  methods,
  session,
  controls,
  children,
}: {
  draftKey: string;
  image: ImageSummary;
  listing: ImageListing | null;
  runs: Run[];
  agentLabel: (model: string) => string;
  viewing: string | null;
  onView: (version: string | null) => void;
  renderCall?: (call: ImageCall) => ReactNode;
  onOpenVersion?: (name: string, version: string) => void;
  header?: ReactNode;
  live: {
    since: string;
    current: { call: Call; number: number } | null;
    stopping: boolean;
    onStop: () => void;
  } | null;
  failure: string | null;
  onDismissFailure: () => void;
  problem: Problem | null;
  footerBanner?: ReactNode;
  composerLabel: string;
  placeholder: string;
  message: string;
  onMessageChange: (value: string) => void;
  marks: Mark[];
  references: Reference[];
  edited: string | null;
  sending: boolean;
  sendLabel: string;
  onSend: () => void;
  agent: Agent;
  picks: Picks;
  methods: ImageMethods;
  session: Session;
  controls?: ReactNode;
  children?: ReactNode;
}) {
  const [picking, setPicking] = useState(false);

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
    <div className="flex min-h-0 flex-1 flex-col" onPaste={pasted}>
      {header}
      <Thread
        image={image}
        runs={runs}
        label={agentLabel}
        viewing={viewing}
        onView={onView}
        renderCall={renderCall}
        images={listing?.images}
        onOpenVersion={onOpenVersion}
      />
      {live && (
        <LiveStrip
          since={live.since}
          current={live.current}
          stopping={live.stopping}
          onStop={live.onStop}
        />
      )}
      <footer className="shrink-0 border-t border-line bg-panel p-3">
        {notes && <div className="mb-2.5 flex flex-col gap-2">{notes}</div>}
        {footerBanner}
        <Composer
          label={composerLabel}
          placeholder={placeholder}
          value={message}
          onChange={onMessageChange}
          marks={marks}
          references={references}
          onRemoveMark={(id) => removeMark(draftKey, id)}
          onRemoveReference={(id) => removeReference(draftKey, id)}
          onAttach={() => setPicking(true)}
          onFiles={(transfer) =>
            addFiles(draftKey, imageFiles(transfer), Infinity)
          }
          onSend={onSend}
          sending={sending}
          blocked={problem ? (problem.title ?? problem.text) : null}
          sendLabel={sendLabel}
        >
          <AgentPicker agent={agent} picks={picks} methods={methods} />
          {controls}
          <Switch
            checked={session.continuing}
            onChange={(next) => setResume(draftKey, next)}
            disabled={!session.continuable}
            title={session.hint}
          >
            Continue session
          </Switch>
        </Composer>
      </footer>
      <ReferenceLibrary
        open={picking}
        onOpenChange={setPicking}
        target={draftKey}
        references={references}
        room={Infinity}
        full={null}
        listing={listing}
        source={image.name}
        edited={edited}
      />
      {children}
    </div>
  );
}
