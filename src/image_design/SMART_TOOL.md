---
smart_tool_format: 1
name: image-design
version: 0.7.0
description: >-
  Image creation and editing workspace
use_cases:
  - >-
    Generate a new image, such as concept art or an infographic
  - >-
    Edit an existing image
platforms:
  - linux
  - macos
  - windows
requires:
  - name: uv
    purpose: >-
      uv on PATH for using the tool and agents to run generated scripts.
    optional: false
    install: https://docs.astral.sh/uv/getting-started/installation/
  - name: openai-api-key
    purpose: >-
      OPENAI_API_KEY, and image-design installed with the openai extra, for generate-openai-image.
      Without them, images cannot be made through the OpenAI Images API.
    optional: true
    install: https://platform.openai.com/api-keys
  - name: codex-sign-in
    purpose: >-
      The Codex CLI signed in with ChatGPT or an API key, for the codex agent provider.
      generate-chatgpt-image needs the ChatGPT sign-in.
      Without it, the agentic capabilities cannot run through codex.
    optional: true
    install: https://developers.openai.com/codex/auth
  - name: elevenlabs-account
    purpose: >-
      An ElevenLabs account, signed in to once with `image-design sign-in-image-provider`, for generate-elevenlabs-image.
      Without it, images cannot be made through ElevenLabs.
    optional: true
    install: https://elevenlabs.io/app/sign-up
  - name: claude-credentials
    purpose: >-
      ANTHROPIC_API_KEY, or a cloud provider's credentials, for the claude agent provider.
      Without them, the agentic capabilities cannot run through claude.
    optional: true
    install: https://code.claude.com/docs/en/agent-sdk/quickstart
---

Image creation and editing tool.

Every capability works in a workspace, the top-level directory of the user's project: the working directory, or the
one `--workspace` names. The images are kept in its `.image-design`, and the tool's data for them in
`.image-design/.agents`. The image's agent runs in the workspace, so it can use the rest of the project.
