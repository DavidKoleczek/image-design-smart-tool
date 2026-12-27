---
name: prompting-nano-banana-images
description: >-
  How to prompt Nano Banana 3, Google's image model, through `image-design generate-elevenlabs-image`.
  Load before writing a call with the model gemini-nano-banana-3.
---

## Write the prompt

Describe the scene, don't just list keywords. A narrative, descriptive paragraph will almost always produce a better,
more coherent image than a list of disconnected words. Follow [Subject] + [Action] + [Location/context] + [Composition]
+ [Style/specs]:

```text
A matte ceramic espresso cup with a thin gold rim, steam rising from fresh crema, resting solidly on a travertine
counter in morning window light. Low angle, cup in the left third with clean space on the right for copy.
```

- Be specific: Instead of "fantasy armor," write "ornate elven plate armor, etched with silver leaf patterns, with a
  high collar and pauldrons shaped like falcon wings."
- Provide context and intent: Explain the purpose of the image. "Create a minimalist skincare wordmark logo for frosted
  glass packaging" outperforms "Create a logo."
- Use a photographer's brief for realism: Name the camera, lens, film stock, light, and imperfect texture, plus a short
  avoid list: "Shot on a medium-format 6x7 film camera, 105mm lens, warm 400-speed color negative film, natural window
  light. Visible skin pores, natural fabric weave, and creases. Avoid: airbrushed skin, HDR, CGI sheen, stock-photo
  posing."
- Describe complex scenes from back to front: background first, midground next, foreground subjects last.
- Favor positive framing: Describe "empty cobblestone street" rather than "no cars," saving negatives for clean
  exclusions ("no logos, no watermarks") and removals ("remove the mug").
- Quote each piece of text separately with its role, such as headline, stat, or label. Leaving small text unspecified
  invites filler copy.
- Replace vague adjectives ("brand red," "clean serif") with HEX values, such as #1626C7, and named fonts.

## Edits

Follow [Change] + [Target] + [Material/color details] + [Keep clause]. End every edit with the keep clause, which names
what must stay identical:

```text
Reupholster the cobalt sofa in this Milanese design gallery in warm terracotta boucle (#C86D49) and swap the green
marble plinth for honed travertine. Keep the amber Murano glass lamp, glass vessels, terrazzo floor, daylight, and
camera angle identical.
```

- Target one unambiguous element: Point by position ("the pendant lamp on the left"), reference number ("image 2"), or
  colored mark ("circled in red"). With marks, say what each colored mark means.
- To ensure critical details, like a face or logo, are preserved during an edit, describe them in great detail along
  with the edit request.

## References

Label reference images by role, and what not to copy, so unwanted backgrounds or lighting don't bleed in: "Place the
ceramic vase from image 1 onto the wooden table from image 2". The image being edited is image 1, then its marked copy
when there are marks, then each `--reference` in the order given.

The model keeps the resemblance of up to 4 characters and the fidelity of up to 10 objects.

## Fixes for common issues

- Edit changed untouched areas: Add a keep clause. If it still drifts, circle the area.
- People look plastic or pasted onto the background: Describe concrete skin texture ("fine lines, pores, natural
  freckles, prominent film texture"), and specify how the scene's light bounces on skin, hair, and eyes.
- Phantom light or unwanted logos: Name every light source ("lit only by the amber lamp; no ceiling lights"), add "no
  logos, no extra text," and cut anything you don't want drawn.
- Quality softens across long chains: Branch variants in 1-2 hops from one sharp version.

## Flags that change the result

- `--aspect-ratio`: From `1:8` to `8:1`. Set it whenever you need a predictable frame. Without it, the model picks one
  from the prompt.
- `--resolution`: Keep `1K` for rapid iteration, or set `2K` for dense typography and fine texture. `8K` costs ten times
  as much as `1K`.
- `--background transparent`: A cutout with real transparency. Describe an "isolated subject on a transparent
  background," and avoid mentioning "checkerboard," "white background," or "solid background." Add "no cast shadow", or
  ask for a "soft, semi-transparent contact shadow".
- `--thinking-level`: `minimal` for rapid drafts, simple edits, and tight background lock, `medium` for general
  generation and everyday edits, and `high` for dense multilingual typography and multi-object layouts.

## Further reading

- https://cloud.google.com/blog/products/ai-machine-learning/ultimate-prompting-guide-for-nano-banana: The ultimate Nano Banana 3 prompting guide.
- https://docs.cloud.google.com/gemini/platform/models/capabilities/gemini-image-generation-best-practices: Gemini image generation best practices.
- https://aistudio.google.com/docs/image-generation#prompt-guide: Example prompts by kind of image and edit.
