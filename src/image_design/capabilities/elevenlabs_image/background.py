"""The process a detached `generate_elevenlabs_image` run runs in; see shared/images/detach.py."""

from image_design.capabilities.elevenlabs_image import generate
from image_design.shared.images import detach


def main() -> int:
    return detach.serve(lambda request: generate.start(generate.ElevenLabsImageRequest.model_validate_json(request)))


if __name__ == "__main__":
    raise SystemExit(main())
