"""What drawing an SVG takes, and whether an agent provider is installed to draw it."""

from image_design.capabilities.svg_image.check import EXPORT_FORMATS
from image_design.schemas import DEFAULT_SVG_CANVAS, SVG_SUFFIX, SvgImageMethod
from image_design.shared.images.agent_methods import agent_setup


def describe() -> SvgImageMethod:
    setup = agent_setup()
    return SvgImageMethod(
        ready=setup.problem is None,
        problem=setup.problem,
        formats=[SVG_SUFFIX],
        models=setup.models,
        default=setup.default,
        default_canvas=DEFAULT_SVG_CANVAS,
        export_formats=list(EXPORT_FORMATS),
    )
