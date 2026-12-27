---
name: prompting-muse-images
description: >-
  How to prompt Muse Image 2, Meta's image model, through `image-design generate-elevenlabs-image`. 
  Load before writing a call with muse-image-2.
---

## Write the prompt

Describe the subject, setting, style and framing in connected paragraphs. Keep lighting, scale, season and materials
consistent. Put any words that should appear in the image in quotes, each with its type and its place.

```text
A clean editorial product poster for a fictional ceramics brand. In the center, a faceted ceramic mug in a deep teal
speckled glaze with a natural cork band around its base, standing on a pale sand-colored backdrop in soft window light,
with a gentle soft shadow. Minimal, modern layout with generous negative space and a refined magazine feel. At the top,
the headline "Warm Up Season" in large elegant serif type. At the bottom right, in small type: "Shop the winter
collection". No other text, no logos.
```

Muse Image has no internet access and cannot look up visual references. If the image depends on current facts or a
webpage the user mentions, look them up before the call and put the verified details directly in the prompt. If
appearance matters, send a reference image.

## Realistic images

Use these only for a photorealistic image. For an illustrated portrait or an animated character, preserve the requested
art style.

- Use shot, scene, physical evidence, context, finish as a flexible scaffold. Choose the photographic genre first, then
  specify viewpoint, distance, framing and light. Describe their visible consequences rather than listing camera
  specifications.
- Show concrete physical relationships: where subjects look, what touches what, how weight is supported, and how the
  surroundings respond. Use a few contextual details, and avoid filling every background with clutter.
- Describe exposure before adding texture: where highlights lose detail, shadows retain broad shapes, and distance
  limits resolution. Apply the same lighting and exposure to people and surroundings.
- For people, explicitly place the exposure effects on cheeks, hands and clothing, not just the background. Express
  emotion through concrete actions, pauses and relationships between people, without prescribing every facial movement.
- Direct beauty through composition, tonal depth, restrained color and areas of rest. Avoid making every surface equally
  sharp, bright or saturated.
- Anchor materials in their surroundings: metal reflects colors, feet press into ground, thin leaves transmit light, and
  distant hills lose contrast.
- "Make it realistic," elaborate skin descriptions, grain and blur are not reliable fixes.
- For a film-print look, try slightly underexposed 35mm, restrained color, lifted shadows, irregular grain and faint
  halation across the scene.

```text
A deadpan editorial photograph of a sidewalk orange-juice stall built around an enormous vintage mechanical fruit press.
The vendor stands to the side turning a long handwheel, with a crate of oranges by one foot. Bright midday sun strikes
the vendor's cheek, forearm and faded shirt shoulder, washing away their finest detail. The press casts a dense
geometric shadow across the paving, and its worn metal reflects muted street colors. Leave generous blank wall around
the machine to emphasize the disproportion.
```

## References

In the prompt, use `@Image1` for the first image, `@Image2` for the second, and so on, and say what each one is for.
Tags are case-sensitive. The image being edited comes first, then its marked copy when there are marks, then each
`--reference` in the order given.

- Style reference: Pick an example that shows the look the user wants. Name the qualities to carry over, such as the
  linework, palette, or paper texture.
- Character reference: Pick a view that shows the features needed in the new scene. For a full-body mascot, use an image
  that shows its silhouette and costume.
- For a character that recurs across images, make a character sheet first and send it with each call: front, side and
  back views and a close-up of the head, at the same scale on a plain background, with no text or labels.

```text
Draw the fox from @Image1 buying a midnight ferry ticket. Keep its torn ear and blue scarf.
Use the two-color ink and rough paper of @Image2. Frame the ticket window head-on.
```

## Edits

Name the one thing to change, say how it should look, and list what must stay the same, every line of text included.

```text
Change only the headline at the top from "Warm Up Season" to "Winter Blend", in the same typeface, size, color and
position. Keep everything else exactly as it is: the mug, its teal speckled glaze, the cork band, the backdrop, the
light and shadows, and the small "Shop the winter collection" at the bottom right.
```

## The shape

`--aspect-ratio`, from `9:16` to `21:9`, is the only setting. For a preferred aspect ratio, describe it in the prompt
and leave the flag out. For a required one, set it. There is no transparent background, so ask for a plain one when the
subject should stand alone.

## Further reading

- https://dev.meta.ai/docs/skills/image-generation.md: Meta's guide to prompting Muse Image.
- https://dev.meta.ai/docs/muse-image: What Muse Image 2 does, with its limits.
- https://dev.meta.ai/docs/cookbook/precise-multi-turn-edit: Editing one thing at a time, with every prompt.
- https://dev.meta.ai/models/muse-image: Sample prompts, most of them photographs.
