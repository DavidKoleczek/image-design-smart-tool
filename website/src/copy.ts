// Single source for website copy. Evaluation task titles and prompts live in site/evaluations/tasks/*.toml.

export const COPY = {
  site: {
    name: "Image Design",
  },

  seo: {
    title: "Image Design - Create, edit, and organize project images with AI",
    description:
      "Create, edit, and organize your project's images in one workspace. Combine OpenAI, ElevenLabs, ChatGPT, and code-drawn SVG with coding agents, CLI, Python, MCP Apps, and Windows.",
    evalsTitle: "Evaluations - Image Design",
    evalsDescription:
      "Image Design evaluations comparing OpenAI API, ElevenLabs, ChatGPT via Codex, and code-drawn SVG across five real-world image creation and editing tasks.",
    ogImageAlt:
      "Image Design preview showing the markup app alongside a generated retro movie poster and a winter camper van sticker.",
  },

  nav: {
    homeAriaLabel: "Image Design home",
    evals: "Evals",
    docs: "Docs",
    github: "GitHub",
  },

  footer: {
    parentLabel: "Amplifier Smart Tool",
  },

  home: {
    hero: {
      leadLines: [
        "Create, edit, and organize your project's images in one workspace.",
      ],
      install: {
        tabsAriaLabel: "Install method",
        windowsTab: "Windows",
        agentTab: "Agent",
        agentTabNote: "(Other Platforms)",
        windowsPrefix: "Install the app from",
        windowsLinkLabel: "GitHub",
        agentPromptPrefix: "Go to",
        agentPromptSuffix: "and install it.",
        copyAriaLabel: "Copy install prompt",
        copyTitle: "Copy prompt",
        copiedTitle: "Copied",
        copiedStatus: "Install prompt copied to clipboard.",
      },
      videoFallback: "Watch the Image Design demo video",
    },

    appShowcase: {
      title: "Steer, mark up, and stay consistent",
      lead: "Provide feedback directly on images, pin references to create a consistent style across your project, and compare versions easily. Runs in your browser, inline as an MCP App, or from the Windows tray.",
      carouselAriaLabel: "Image Design app screenshots",
      tabsAriaLabel: "App views",
      slides: {
        markup: {
          label: "Mark up",
          alt: "Image Design app with numbered arrows drawn on a thumbtack character and edit instructions ready to send",
        },
        versions: {
          label: "Versions",
          alt: "Image Design app showing the edited green thumbtack beside version history and the agent activity feed",
        },
        references: {
          label: "References",
          alt: "Image Design app reference picker listing workspace images to keep styles consistent",
        },
        providers: {
          label: "Providers",
          alt: "Image Design app new image form showing agent, image provider, and SVG options",
        },
      },
    },

    evalsShowcase: {
      title: "Not just image gen. Not just an agent.",
      lead: "OpenAI, ElevenLabs, ChatGPT, and code-drawn SVG expertise all in one. Picks the best based on the task.",
      ctaLabel: "View evaluations",
      carouselAriaLabel: "Evaluation results",
      tabsAriaLabel: "Evaluation tasks",
    },
  },

  evalsPage: {
    title: "Evaluations",
    sectionAriaLabel: "Evaluation results",
    taskTabsAriaLabel: "Evaluation tasks",

    promptsDrawer: {
      summary: "Prompts",
      promptLabel: "Prompt",
      referenceImageLabel: "Reference image",
      startingImageLabel: "Starting image",
    },

    picker: {
      ariaLabel: "Models to compare",
      title: "Models",
      defaultsButton: "Defaults",
      allButton: "All",
    },

    emptyState: {
      title: "Select one or more models to compare",
      showDefaults: "Show defaults",
      showAll: "Show all",
    },

    cards: {
      inspectTitle: "Inspect full size",
      svgLinkLabel: "SVG",
      openSvgLabel: "Open SVG",
      stepOneLabel: "Step 1",
      finalLabel: "Final",
      originalLabel: "Original",
      editedLabel: "Edited",
    },

    lightbox: {
      ariaLabel: "Full size evaluation result",
      stageGroupAriaLabel: "Stage",
      prevAriaLabel: "Previous model",
      nextAriaLabel: "Next model",
      closeAriaLabel: "Close",
      refDialogAriaLabel: "Reference image",
    },

    chatgptRunLabel: "Codex",

    methods: {
      openai: "OpenAI API",
      elevenlabs: "ElevenLabs",
      chatgpt: "ChatGPT",
      svg: "SVG",
    },

    setup: {
      title: "Evaluation setup",
      paragraphs: [
        "Each evaluation runs in a fresh temporary workspace with any starting image copied in beforehand. Image provider runs are directed by a design agent (always GPT 6.3 Astra on Medium running Codex) using the exact prompts under Prompts. That agent writes prompts for the image provider, sets options, and checks drafts before saving the final version. This is why the time is greater than just calling the image API would be. Cost is just the cost of the model API however. Code-drawn SVG runs give the same prompts to a coding agent building Python scripts rendered with resvg.",
        "Transparency is requested on the sticker and pushpin tasks if the provider supports it. Multi-step and seeded tasks let you toggle between Step 1 or Original and the final edited image.",
      ],
    },
  },
} as const;
