"""Build a catalog from the same parser used by the child process."""

import json
import optparse
import shlex
from dataclasses import asdict, dataclass

from yt_dlp.options import create_parser
from yt_dlp.version import __version__ as VERSION


@dataclass(frozen=True)
class Option:
    group: str
    names: tuple[str, ...]
    status: str
    help: str
    count: int
    kind: str
    metavar: str
    choices: tuple[str, ...]
    action: str
    dest: str | None

    @property
    def key(self):
        return next((n for n in self.names if n.startswith("--")), self.names[0])

    def validate(self, values):
        if len(values) != self.count:
            raise ValueError(f"{self.key} expects {self.count} values")
        for value in values:
            if "\0" in value:
                raise ValueError("Null characters are not supported")
            if self.choices and value not in self.choices:
                raise ValueError(f"{self.key} expects one of {', '.join(self.choices)}")
            if self.kind in ("int", "float"):
                try:
                    (int if self.kind == "int" else float)(value)
                except ValueError:
                    raise ValueError(f"{self.key} expects a number") from None


def generate():
    parser = create_parser()
    for group in [*parser.option_groups, parser]:
        for opt in group.option_list:
            status = "public"
            help_text = opt.help
            if group is parser:
                status = "deprecated"
                help_text = (
                    "Deprecated. This engine only emits a warning. Remove this entry when migrating."
                )
            elif opt.help == optparse.SUPPRESS_HELP:
                status = "hidden"
                help_text = f"Compatibility option. Internal setting {opt.dest}. Behavior may change between releases."
            yield Option(
                getattr(group, "title", None) or "Deprecated",
                tuple(opt._short_opts + opt._long_opts),
                status,
                help_text,
                opt.nargs if opt.takes_value() else 0,
                opt.type or "switch",
                opt.metavar or "",
                tuple(opt.choices or ()),
                opt.action,
                opt.dest,
            )


OPTIONS = tuple(generate())
INDEX = {name: o for o in OPTIONS for name in o.names}
GROUPS = list(dict.fromkeys(o.group for o in OPTIONS))


def parse_config(text):
    tokens = iter(shlex.split(text, comments=True))
    result = []
    for token in tokens:
        name, sep, value = token.partition("=")
        if name not in INDEX:
            raise ValueError(
                f"Unsupported option or positional input at argument {len(result) + 1}. Use the source box for URLs."
            )
        opt = INDEX[name]
        values = [value] if sep else []
        while len(values) < opt.count:
            try:
                values.append(next(tokens))
            except StopIteration:
                raise ValueError(f"Missing value for {name}") from None
        opt.validate(values)
        result.append([name, *values])
    return result


def manifest():
    return {o.key: asdict(o) for o in OPTIONS}


def differences(old, new):
    return {
        k
        for k in old.keys() | new.keys()
        if json.dumps(old.get(k), sort_keys=True) != json.dumps(new.get(k), sort_keys=True)
    }


if __name__ == "__main__":
    print(json.dumps({"version": VERSION, "options": manifest()}, indent=2))
