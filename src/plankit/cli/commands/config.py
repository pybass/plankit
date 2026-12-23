# ruff: noqa: T201  # a command reports by printing
import json

from plankit.cli import params


def run(*, core: params.InjectedCore) -> None:
    """Print the settings that plankit works with: each value from the config file, or its default."""
    # The first line is a TOML comment, so the whole output is still TOML.
    print(f"# {core.config_file}" if core.config_file.is_file() else f"# {core.config_file} does not exist: the defaults")
    # JSON writes a list of strings the way TOML does.
    print(f"review.default_agents = {json.dumps(core.config.review.default_agents)}")
    theme = core.config.tui.theme
    if theme is None:
        # TOML has no value for "not set", so a comment says it.
        print("# tui.theme is not set: the default theme")
    else:
        # ensure_ascii=False: JSON escapes a character outside the BMP as two halves, and TOML refuses such an escape.
        print(f"tui.theme = {json.dumps(theme, ensure_ascii=False)}")
    print(f"tui.text_width = {json.dumps(core.config.tui.text_width)}")
    if not core.config.tags:
        print("# no tags are set: only the system tags of `plankit tags`")
    for name, description in core.config.tags.items():
        print(f"tags.{name} = {json.dumps(description, ensure_ascii=False)}")
