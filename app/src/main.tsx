import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import "./index.css";
import { App } from "@/app/App";
import { loadSettings } from "@/app/settings";
import { refreshWorkspaces } from "@/app/workspaces";
import { ErrorBoundary } from "@/components/ErrorBoundary";
import { Notice } from "@/components/ui/notice";
import { TooltipProvider } from "@/components/ui/tooltip";
import { loadMethods } from "@/features/request/lib/models";
import { loadConfig } from "@/features/settings/lib/config";
import { loadKey } from "@/features/settings/lib/key";
import { loadWindowsApp } from "@/features/settings/lib/windowsApp";
import { describe } from "@/lib/errors";
import { connect } from "@/lib/host";
import { until } from "@/lib/online";

const root = createRoot(document.getElementById("root")!);

try {
  await connect();
  // Before the view first paints, so it opens in the person's theme and layout, on the workspace the app shows, with
  // what the Windows app keeps when it started the server. These wait for a server that does not answer, which the app
  // then says.
  await Promise.race([
    Promise.all([
      loadSettings(),
      refreshWorkspaces(),
      loadMethods(),
      loadKey(),
      loadConfig(),
      loadWindowsApp(),
    ]),
    until(false),
  ]);
  root.render(
    <StrictMode>
      <TooltipProvider>
        <ErrorBoundary what="The app" className="m-4">
          <App />
        </ErrorBoundary>
      </TooltipProvider>
    </StrictMode>,
  );
} catch (cause) {
  root.render(
    <Notice title="Could not connect to the host." className="m-4">
      {describe(cause)}
    </Notice>,
  );
}
