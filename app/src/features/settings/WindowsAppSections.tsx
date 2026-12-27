import { useEffect, useState } from "react";

import type { AppFolders, WindowsApp } from "@/api/types";
import { openAppFolder, readAppFolders } from "@/api/workspace";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Notice } from "@/components/ui/notice";
import { Switch } from "@/components/ui/switch";
import {
  lookForUpdate,
  setStartAtSignIn,
  update,
} from "@/features/settings/lib/windowsApp";
import { SettingsSection } from "@/features/settings/SettingsSection";
import { APP_NAME, VERSION } from "@/lib/brand";
import { describe } from "@/lib/errors";

// A host that serves no version still gets the app's name there.
const VERSION_LABEL = VERSION ? `v${VERSION}` : APP_NAME;

/** Who the Agent Skill is installed for, as the skills CLI names them. */
function skillFor(names: string[]): string {
  if (names.length === 0) {
    return "In the shared folder only";
  }
  return names.length > 2
    ? `For ${names[0]}, ${names[1]}, and ${names.length - 2} more`
    : `For ${names.join(" and ")}`;
}

/**
 * The folder of the settings that are the same in every workspace, read each time Settings opens, which opens in the
 * person's file manager.
 */
export function GlobalSettings() {
  const [folders, setFolders] = useState<AppFolders | null>(null);
  const [error, setError] = useState<string | null>(null);
  const path = folders?.settings;

  useEffect(() => {
    let current = true;
    readAppFolders().then(
      (read) => current && setFolders(read),
      (cause: unknown) =>
        current &&
        setError(
          `Could not read where the global settings are. ${describe(cause)}`,
        ),
    );
    return () => {
      current = false;
    };
  }, []);

  const open = () => {
    setError(null);
    openAppFolder("settings").catch((cause: unknown) =>
      setError(describe(cause)),
    );
  };

  return (
    <div className="px-2 py-1.5">
      <button
        type="button"
        disabled={!path}
        onClick={open}
        title={path && `Open ${path}`}
        className="-mx-1 flex w-[calc(100%+0.5rem)] cursor-default items-start gap-2 rounded-sm p-1 text-left hover:bg-hover disabled:hover:bg-transparent"
      >
        <Icon name="folder" className="mt-0.5 text-ink-muted" />
        <span className="min-w-0 flex-1">
          <span className="block">Global settings</span>
          <span className="mt-0.5 block mono-annotation break-all text-ink-muted">
            {path ?? "..."}
          </span>
        </span>
        <Icon name="link-out" className="mt-0.5 text-ink-muted" />
      </button>
      {error && <Notice className="mt-1">{error}</Notice>}
    </div>
  );
}

/** What the Windows app keeps, since it is about how the app starts, and its Agent Skill. */
export function ThisComputer({
  windowsApp,
  onChooseSkill,
}: {
  windowsApp: WindowsApp;
  onChooseSkill: () => void;
}) {
  const [problem, setProblem] = useState<string | null>(null);
  const skill = windowsApp.skill;

  const changeStartAtSignIn = (on: boolean) => {
    setProblem(null);
    setStartAtSignIn(on).catch((cause: unknown) => setProblem(describe(cause)));
  };

  return (
    <SettingsSection label="This computer">
      <Switch
        className="flex h-7"
        checked={windowsApp.start_at_sign_in}
        onChange={changeStartAtSignIn}
      >
        Start when I sign in
      </Switch>
      <div className="mt-1.5 flex items-center gap-2">
        <div className="min-w-0 flex-1">
          <p className="text-label">Agent Skill</p>
          <p className="text-caption text-ink-muted">
            {skill
              ? skillFor(skill.agents)
              : "Teaches your agents to create and edit images."}
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={onChooseSkill}>
          {skill ? "Change" : "Install"}
        </Button>
      </div>
      {problem && <Notice className="mt-1.5">{problem}</Notice>}
    </SettingsSection>
  );
}

/** This version, with the newer one the Windows app has found, or a look for one. */
export function Update({ windowsApp }: { windowsApp: WindowsApp }) {
  const [checking, setChecking] = useState(false);
  const [looked, setLooked] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);

  const check = () => {
    setProblem(null);
    setChecking(true);
    lookForUpdate()
      .then(() => setLooked(true))
      .catch((cause: unknown) => setProblem(describe(cause)))
      .finally(() => setChecking(false));
  };
  const install = () => {
    setProblem(null);
    update().catch((cause: unknown) => setProblem(describe(cause)));
  };

  const version = windowsApp.update;
  return (
    <div className="px-2 pb-1">
      <div className="flex h-6 items-center gap-2">
        <p className="flex-1 mono-annotation text-ink-muted">{VERSION_LABEL}</p>
        {version === null && (
          <Button
            variant="secondary"
            size="sm"
            disabled={checking}
            onClick={check}
          >
            {checking ? "Checking..." : "Check for updates"}
          </Button>
        )}
      </div>
      {version === null ? (
        looked &&
        !checking && (
          <p
            role="status"
            className="mt-1 text-right text-caption text-ink-muted"
          >
            This is the newest version.
          </p>
        )
      ) : windowsApp.updating ? (
        <p role="status" className="flex h-6 items-center text-label">
          Updating to {version}...
        </p>
      ) : (
        <div className="mt-1 flex items-center gap-2">
          <span className="size-1.5 shrink-0 rounded-full bg-accent" />
          <p className="flex-1 text-label">Version {version} is available.</p>
          <Button variant="primary" size="sm" onClick={install}>
            Update
          </Button>
        </div>
      )}
      {problem && <Notice className="mt-1.5">{problem}</Notice>}
    </div>
  );
}
