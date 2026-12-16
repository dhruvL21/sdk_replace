"""Explicit tool contracts and deterministic command dispatch."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, replace
import math
import re
from typing import Literal

from .text import extract


_TYPES = {str: "string", int: "integer", float: "number", bool: "boolean"}


@dataclass(frozen=True)
class Field:
    """A scalar tool parameter. Optional fields may be omitted."""

    kind: type = str
    required: bool = True
    choices: tuple[str, ...] = ()
    minimum: int | float | None = None
    maximum: int | float | None = None
    max_length: int | None = None

    def __post_init__(self):
        if self.kind not in _TYPES:
            raise ValueError("Supported kinds are str, int, float and bool.")
        if type(self.required) is not bool:
            raise ValueError("required must be a boolean.")
        if isinstance(self.choices, str):
            raise ValueError("Provide a collection of choices.")
        if self.choices and (self.kind is not str or any(type(v) is not str for v in self.choices)):
            raise ValueError("choices must contain strings for a string field.")
        if self.max_length is not None and (
            self.kind is not str or type(self.max_length) is not int or self.max_length < 1
        ):
            raise ValueError("max_length applies to strings and must be a positive integer.")
        for bound in (self.minimum, self.maximum):
            if bound is not None and (
                self.kind not in (float, int) or type(bound) not in (float, int)
                or (type(bound) is float and not math.isfinite(bound))
            ):
                raise ValueError("Bounds require finite numeric values and a numeric field.")
        if self.minimum is not None and self.maximum is not None and self.minimum > self.maximum:
            raise ValueError("minimum exceeds maximum.")

    def error(self, value: object) -> str | None:
        if type(value) is not self.kind and not (self.kind is float and type(value) is int):
            return "wrong_type"
        if isinstance(value, str):
            if not value.strip():
                return "blank"
            if self.choices and value not in self.choices:
                return "invalid_choice"
            if self.max_length is not None and len(value) > self.max_length:
                return "too_long"
        if isinstance(value, (float, int)):
            if isinstance(value, float) and not math.isfinite(value):
                return "non_finite"
            if self.minimum is not None and value < self.minimum:
                return "below_minimum"
            if self.maximum is not None and value > self.maximum:
                return "above_maximum"
        return None

    def parse(self, text: str) -> object:
        """Convert a command capture to a scalar. Bounds are checked by validate()."""
        if self.kind is bool:
            if text.lower() not in ("true", "false"):
                raise ValueError("Expected true or false.")
            return text.lower() == "true"
        return self.kind(text)

    def schema(self) -> dict:
        result = {"type": _TYPES[self.kind]}
        if self.kind is str:
            result["pattern"] = r"\S"
        if self.choices:
            result["enum"] = list(dict.fromkeys(self.choices))
        for key, bound in (("minimum", self.minimum), ("maximum", self.maximum), ("maxLength", self.max_length)):
            if bound is not None:
                result[key] = bound
        return result


def validate(fields: Mapping[str, Field], data: Mapping[str, object]) -> dict[str, str]:
    """Return field-level problem codes, without echoing input values."""
    errors = {key: "unexpected" for key in data if key not in fields}
    for name, field in fields.items():
        if name not in data:
            if field.required:
                errors[name] = "missing"
        elif problem := field.error(data[name]):
            errors[name] = problem
    return errors


@dataclass(frozen=True)
class Tool:
    name: str
    handler: Callable[..., object]
    fields: Mapping[str, Field]
    commands: tuple[str, ...] = ()
    description: str = ""
    requires_approval: bool = False

    def schema(self) -> dict:
        return {
            "name": self.name,
            "description": self.description,
            "requires_approval": self.requires_approval,
            "inputSchema": {
                "type": "object",
                "properties": {key: field.schema() for key, field in self.fields.items()},
                "required": [key for key, field in self.fields.items() if field.required],
                "additionalProperties": False,
            },
        }


@dataclass(frozen=True)
class Result:
    status: Literal["ok", "invalid", "unknown", "ambiguous", "approval_required", "preview", "incomplete"]
    tool: str | None = None
    output: object = None
    errors: dict[str, str] | None = None
    arguments: dict[str, object] | None = None


def extract_fields(text: str, fields: Mapping[str, Field], patterns: Mapping[str, str]) -> Result:
    """Extract and validate a record. Repeated fields must agree after conversion."""
    if set(patterns) - fields.keys():
        raise ValueError("Each pattern needs a corresponding field.")
    values = {}
    errors = {}
    for entity in extract(text, patterns):
        name = entity.label
        try:
            value = fields[name].parse(entity.value)
        except (ValueError, OverflowError):
            errors[name] = "wrong_type"
            continue
        if name in values and values[name] != value:
            errors[name] = "conflicting_values"
        values[name] = value
    problems = validate(fields, values) | errors
    if problems:
        return Result("invalid", errors=problems)
    return Result("ok", output=values)


class Agent:
    """A local, stateless dispatcher for trusted tools and full-command patterns."""

    def __init__(self, tools: Iterable[Tool], *, max_chars: int = 4096):
        if type(max_chars) is not int or max_chars < 1:
            raise ValueError("max_chars must be a positive integer.")
        self._max_chars = max_chars
        self._tools: dict[str, Tool] = {}
        self._commands = []
        for tool in tools:
            if not tool.name or tool.name in self._tools:
                raise ValueError("Tool names must be unique and nonempty.")
            if isinstance(tool.commands, str) or not callable(tool.handler):
                raise ValueError("Provide a callable handler and a collection of commands.")
            if type(tool.requires_approval) is not bool:
                raise ValueError("requires_approval must be a boolean.")
            tool = replace(tool, fields=dict(tool.fields))
            self._tools[tool.name] = tool
            for command in tool.commands:
                pattern = re.compile(command, re.IGNORECASE)
                if set(pattern.groupindex) - tool.fields.keys():
                    raise ValueError(f"Unknown capture in command for {tool.name}.")
                self._commands.append((pattern, tool))

    def schemas(self) -> list[dict]:
        return [tool.schema() for tool in self._tools.values()]

    def form(self, name: str) -> "Form":
        """Open an isolated form to gather one tool's inputs across multiple messages."""
        if name not in self._tools:
            raise ValueError("Unknown tool.")
        return Form(self._tools[name])

    def call(
        self, name: str, arguments: Mapping[str, object], *, preview: bool = False, approved: bool = False,
    ) -> Result:
        """Call by name. Only the host can grant approval through the keyword argument."""
        tool = self._tools.get(name)
        if tool is None:
            return Result("unknown")
        values = dict(arguments)
        errors = validate(tool.fields, values)
        if errors:
            return Result("invalid", name, errors=errors)
        if preview:
            return Result("preview", name, arguments=values)
        if tool.requires_approval and approved is not True:
            return Result("approval_required", name, arguments=values)
        return Result("ok", name, output=tool.handler(**values))

    def run(self, text: str, *, preview: bool = False) -> Result:
        """Match the entire input and decline unknown or overlapping commands."""
        if len(text) > self._max_chars:
            return Result("invalid", errors={"command": "too_long"})
        command = text.strip()
        matches = [(tool, match) for pattern, tool in self._commands if (match := pattern.fullmatch(command))]
        if not matches:
            return Result("unknown")
        if len(matches) > 1:
            return Result("ambiguous")
        tool, match = matches[0]
        values = {}
        for key, raw in match.groupdict().items():
            if raw is not None:
                try:
                    values[key] = tool.fields[key].parse(raw)
                except (ValueError, OverflowError):
                    return Result("invalid", tool.name, errors={key: "wrong_type"})
        return self.call(tool.name, values, preview=preview)


class Form:
    """Collect validated partial fields without dispatching the handler."""

    def __init__(self, tool: Tool):
        self._tool = tool
        self._values: dict[str, object] = {}

    def update(self, fields: Mapping[str, object]) -> Result:
        values = self._values | dict(fields)
        errors = validate(self._tool.fields, values)
        if any(error != "missing" for error in errors.values()):
            return Result("invalid", self._tool.name, errors=errors)
        self._values = values
        if errors:
            return Result("incomplete", self._tool.name, errors=errors)
        return Result("preview", self._tool.name, arguments=dict(values))

    def clear(self) -> None:
        self._values.clear()
