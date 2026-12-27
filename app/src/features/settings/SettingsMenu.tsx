import { useState } from "react";

import { resetLayout, updateSettings, useSettings } from "@/app/settings";
import { Button } from "@/components/ui/button";
import { Icon } from "@/components/ui/icon";
import { Kbd } from "@/components/ui/kbd";
import { Notice } from "@/components/ui/notice";
import {
  Popover,
  PopoverClose,
  PopoverContent,
  PopoverTrigger,
} from "@/components/ui/popover";
import { Segmented } from "@/components/ui/segmented";
import { Tooltip } from "@/components/ui/tooltip";
import { useMethods } from "@/features/request/lib/models";
import { AgentsSection } from "@/features/settings/AgentsSection";
import { ElevenLabsSection } from "@/features/settings/ElevenLabsSection";
import { ImageModelOrder } from "@/features/settings/ImageModelOrder";
import { openKeyDialog } from "@/features/settings/lib/key";
import {
  refreshWindowsApp,
  useWindowsApp,
} from "@/features/settings/lib/windowsApp";
import { SettingsSection } from "@/features/settings/SettingsSection";
import { SkillDialog } from "@/features/settings/SkillDialog";
import {
  GlobalSettings,
  ThisComputer,
  Update,
} from "@/features/settings/WindowsAppSections";
import { APP_NAME, DOCUMENTATION, VERSION } from "@/lib/brand";
import { app } from "@/lib/host";

// A host that serves no version still gets the app's name there.
const VERSION_LABEL = VERSION ? `v${VERSION}` : APP_NAME;
const ROW =
  "flex h-7 w-full cursor-default items-center gap-2 rounded-sm px-2 text-left whitespace-nowrap hover:bg-hover";

/**
 * What is about the app itself: its theme, its agents, its global settings' folder, its keys, its layout, and its
 * docs; and the person's defaults for the tool.
 */
export function SettingsMenu({
  onShortcuts,
}: {
  /** Shows the keyboard shortcuts; absent where there are none, as before a workspace is picked. */
  onShortcuts?: () => void;
}) {
  const { settings, error } = useSettings();
  const { methods } = useMethods();
  const documentation = DOCUMENTATION;
  // Only when the Windows app is what started the server.
  const windowsApp = useWindowsApp();
  const newer = windowsApp?.update ?? null;
  const title =
    newer === null ? "Settings" : `Settings. Version ${newer} is available.`;
  const [open, setOpen] = useState(false);
  // Outside the menu, which closes as the dialog opens.
  const [choosingSkill, setChoosingSkill] = useState(false);

  return (
    <>
      <Popover
        open={open}
        onOpenChange={(opening) => {
          setOpen(opening);
          // It changes from its own menu too.
          if (opening && windowsApp) {
            void refreshWindowsApp();
          }
        }}
      >
        <Tooltip content={title}>
          <PopoverTrigger
            render={
              <Button size="sm" icon aria-label={title} className="relative" />
            }
          >
            <Icon name="sliders" />
            {newer !== null && (
              <span className="absolute top-0.5 right-0.5 size-1.5 rounded-full bg-accent" />
            )}
          </PopoverTrigger>
        </Tooltip>
        <PopoverContent
          label="Settings"
          className="max-h-(--available-height) w-84 overflow-y-auto"
        >
          <SettingsSection label="Theme">
            <Segmented
              label="Theme"
              size="sm"
              full
              value={settings.theme}
              onChange={(theme) =>
                updateSettings((current) => ({ ...current, theme }))
              }
              options={[
                { value: "system", label: "System", icon: "monitor" },
                { value: "light", label: "Light", icon: "sun" },
                { value: "dark", label: "Dark", icon: "moon" },
              ]}
            />
          </SettingsSection>
          <AgentsSection windowsApp={windowsApp} />
          <ElevenLabsSection />
          {windowsApp && (
            <ThisComputer
              windowsApp={windowsApp}
              onChooseSkill={() => {
                setOpen(false);
                setChoosingSkill(true);
              }}
            />
          )}
          <GlobalSettings />
          {error && <Notice className="mx-1 mb-1">{error}</Notice>}
          {methods && (
            <>
              <hr className="-mx-1 my-1 border-line" />
              <SettingsSection label="Agent's Default Image Method">
                <p className="mb-1.5 text-caption text-ink-muted">
                  The priority order the design-image agent picks an image
                  generation method
                </p>
                <ImageModelOrder methods={methods} />
              </SettingsSection>
            </>
          )}
          <hr className="-mx-1 my-1 border-line" />
          {onShortcuts && (
            <PopoverClose className={ROW} onClick={onShortcuts}>
              <span className="flex-1">Keyboard shortcuts</span>
              <Kbd>?</Kbd>
            </PopoverClose>
          )}
          <PopoverClose className={ROW} onClick={openKeyDialog}>
            OpenAI API key
          </PopoverClose>
          {onShortcuts && (
            <button type="button" className={ROW} onClick={resetLayout}>
              Reset layout
            </button>
          )}
          {documentation && (
            <button
              type="button"
              className={ROW}
              onClick={() => void app.openLink({ url: documentation })}
            >
              <span className="flex-1">Documentation</span>
              <Icon name="link-out" className="text-ink-muted" />
            </button>
          )}
          <hr className="-mx-1 my-1 border-line" />
          {windowsApp ? (
            <Update windowsApp={windowsApp} />
          ) : (
            <p className="flex h-6 items-center px-2 mono-annotation text-ink-muted">
              {VERSION_LABEL}
            </p>
          )}
        </PopoverContent>
      </Popover>
      {choosingSkill && windowsApp && (
        <SkillDialog
          installed={windowsApp.skill !== null}
          installedMode={windowsApp.skill?.mode ?? "symlink"}
          onClose={() => setChoosingSkill(false)}
        />
      )}
    </>
  );
}
