"""Conservative source contract, not a Monkey C compiler or runtime proof.

Only the repository's two literal Jungle settings are supported. Source is
lexed (comments/strings are not code), then balanced annotation declarations
are removed before checking each build. Unsupported selection fails closed.
"""
import argparse
import json
from pathlib import Path
import re
import shlex
import sys
import uuid
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
NS = {"iq": "http://www.garmin.com/xml/connectiq"}


class Invalid(ValueError):
    """A contract violation suitable for a concise CLI diagnostic."""


def require(condition, message):
    if not condition:
        raise Invalid(message)


def tokens(text):
    pattern = r'\s+|//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[A-Za-z_][A-Za-z_0-9]*|\d+(?:\.\d+)?|.'
    result = []
    for m in re.finditer(pattern, text):
        value = m.group()
        require(not (value == "/" and text[m.start():].startswith("/*")),
                "Unterminated source comment")
        if value.isspace() or value.startswith(("//", "/*")):
            continue
        result.append(value)
    # Unterminated comments/strings must not silently hide a declaration.
    require('"' not in result and "'" not in result, "Unterminated source string")
    return result


def closing(ts, start):
    pairs = {"(": ")", "{": "}", "[": "]"}
    stack = []
    for i in range(start, len(ts)):
        if ts[i] in pairs:
            stack.append(pairs[ts[i]])
        elif ts[i] in pairs.values():
            require(stack and stack.pop() == ts[i], "Unbalanced source delimiters")
            if not stack:
                return i
    raise Invalid("Unclosed source declaration")


def selected(ts, excluded):
    out = []
    i = 0
    while i < len(ts):
        if ts[i:i+2] == ["(", ":"]:
            end = closing(ts, i)
            following = end + 1
            while following < len(ts) and ts[following] in ("public", "private", "protected", "static", "hidden"):
                following += 1
            # method(:symbol) is an expression, not a declaration annotation.
            if following >= len(ts) or ts[following] not in ("class", "function", "var", "const", "module", "enum"):
                require(ts[end+1:end+3] != ["(", ":"], "Stacked annotations are unsupported; combine them")
                out.extend(ts[i:end+1])
                i = end + 1
                continue
            annotation = ts[i+1:end]
            require(not set(annotation) & {"debug", "release", "test"},
                    "Unsupported SDK build-mode annotation")
            require(all(t == ":" or t == "," or re.fullmatch(r'\w+', t)
                        for t in annotation), "Unsupported annotation expression")
            j = end + 1
            while j < len(ts) and ts[j] not in ("{", ";"):
                j += 1
            require(j < len(ts), "Annotation without declaration")
            stop = closing(ts, j) + 1 if ts[j] == "{" else j + 1
            if excluded not in annotation:
                out.extend(selected(ts[end+1:stop], excluded))
            i = stop
        else:
            out.append(ts[i])
            i += 1
    return out


def declarations(ts, kind, name):
    found = []
    for i in range(len(ts)-1):
        if ts[i:i+2] == [kind, name]:
            j = i + 2
            while j < len(ts) and ts[j] not in ("{", ";"):
                j += 1
            require(j < len(ts) and ts[j] == "{", f"Missing body: {name}")
            found.append(ts[j+1:closing(ts, j)])
    return found


def one(ts, kind, name):
    bodies = declarations(ts, kind, name)
    require(len(bodies) == 1, f"Expected exactly one {kind} {name}, got {len(bodies)}")
    return bodies[0]


def has(ts, sequence):
    return any(ts[i:i+len(sequence)] == sequence for i in range(len(ts)))


def call(ts, name):
    return has(ts, [name, "("])


def jungle(root, spec):
    settings = {}
    for line in (root / spec["jungle"]).read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        match = re.fullmatch(r'([\w.]+)\s*=\s*([\w./-]+)', line)
        require(match is not None, f"Unsupported Jungle syntax: {line}")
        key, value = match.groups()
        require(key not in settings, f"Duplicate Jungle setting: {key}")
        settings[key] = value
    require(settings == {"project.manifest": spec["manifest"],
                         "base.excludeAnnotations": spec["exclude_annotation"]},
            f"{spec['jungle']}: unexpected manifest, exclusions or unsupported override")


def manifest(root, spec):
    tree = ET.parse(root / spec["manifest"])
    apps = tree.findall("iq:application", NS)
    require(len(apps) == 1, "Expected exactly one application")
    app = apps[0]
    require(uuid.UUID(app.get("id", "")) == uuid.UUID(spec["application_id"]),
            f"{spec['manifest']}: application ID differs from independent contract")
    require(app.get("type") == "watch-app" and app.get("entry") == "RangeApp",
            "Unexpected application type or entry")
    perms = [p.get("id") for p in app.findall("iq:permissions/iq:uses-permission", NS)]
    require(len(perms) == len(set(perms)) and set(perms) == set(spec["permissions"]),
            f"{spec['manifest']}: permissions differ from contract")
    require(not app.findall("iq:barrels/*", NS), "Unreviewed barrel dependency")
    devices = [p.get("id") for p in app.findall("iq:products/iq:product", NS)]
    require(devices and all(devices) and len(devices) == len(set(devices)),
            "Missing or duplicate product IDs")
    return set(devices)


def fit_ids(ts):
    constants = {}
    for i in range(len(ts)-4):
        if ts[i] == "const" and ts[i+2] == "=" and ts[i+4] == ";" and ts[i+3].isdigit():
            require(ts[i+1] not in constants, "Ambiguous FIT constant; use unique names")
            constants[ts[i+1]] = int(ts[i+3])
    ids = []
    for i in range(len(ts)-2):
        if ts[i:i+3] != [".", "createField", "("]:
            continue
        stop = closing(ts, i+2)
        args = []
        start = j = i+3
        while j < stop:
            if ts[j] in ("(", "{", "["):
                j = closing(ts, j) + 1
                continue
            if ts[j] == ",":
                args.append(ts[start:j])
                start = j+1
            j += 1
        args.append(ts[start:stop])
        require(len(args) >= 3 and len(args[1]) == 1, "Unsupported FIT field ID expression")
        value = args[1][0]
        require(value.isdigit() or value in constants, f"Unresolved FIT field ID: {value}")
        ids.append(int(value) if value.isdigit() else constants[value])
    return ids


def source(root, contract, variant):
    spec = contract["variants"][variant]
    files = sorted((root / "source").rglob("*.mc"))
    require(files, "No Monkey C sources")
    ts = []
    for path in files:
        raw = tokens(path.read_text())
        # Validate delimiter balance even in excluded declarations.
        closing(["{"] + raw + ["}"], 0)
        ts.extend(selected(raw, spec["exclude_annotation"]))
    factory = one(ts, "function", "createRangeDiagnostics")
    require(factory == ["return", "new", spec["diagnostics_class"], "(", ")", ";"],
            f"{variant}: wrong diagnostics factory")
    base = one(ts, "class", "RangeDiagnosticsBase")
    require(has(ts, ["class", "RangeDiagnosticsBase", "{"]), "Base diagnostics must not inherit behavior")
    require(not set(base) & {"var", "const"}, "Base diagnostics must not initialize state")
    require(has(ts, ["class", spec["diagnostics_class"], "extends", "RangeDiagnosticsBase", "{"]),
            "Diagnostics implementation must inherit the no-op base")
    for method in ["initialize", "configureSessionOptions", "createFitFields",
                   "recordSwingTimestamp", "logSample", "clear"]:
        require(one(base, "function", method) == [], f"Base diagnostics must be no-op: {method}")
    impl = one(ts, "class", spec["diagnostics_class"])
    view = one(ts, "class", "RangeView")
    for method in contract["beta_methods"]:
        require(has(view, ["_diagnostics", ".", method, "("]), f"Missing shared diagnostic hook: {method}")
    require(has(view, ["ActivityRecording", ".", "createSession", "("]), "Missing activity recording")
    ids = fit_ids(ts)
    normal = set(contract["normal_fit_ids"])
    require(normal <= set(ids), f"{variant}: normal activity FIT fields missing")
    if variant == "prod":
        require(impl == tokens('function initialize() { RangeDiagnosticsBase.initialize(); }'),
                "Production diagnostics must remain a no-op subclass")
        # Imports alone don't execute; exclude them before capability checks.
        executable = re.sub(r'\b(?:import|using)\b[^;]*;', '', ' '.join(ts))
        live = tokens(executable)
        # Resolve using aliases before checking diagnostic capability references.
        for match in re.finditer(r'\busing\s+([\w\s.]+?)\s+as\s+(\w+)\s*;', ' '.join(ts)):
            target, alias = match.groups()
            expanded = tokens(target)
            live = [part for token in live for part in (expanded if token == alias else [token])]
        for identifier in contract["diagnostic_identifiers"]:
            require(identifier not in live, f"Production diagnostic capability: {identifier}")
        for name in contract["diagnostic_calls"]:
            require(name not in live, f"Production logging call: {name}")
        require(set(ids) == normal and len(ids) == len(normal),
                "Production includes unclassified or duplicate FIT fields")
    else:
        for method, calls in contract["beta_methods"].items():
            body = one(impl, "function", method)
            for name in calls:
                require(call(body, name), f"Beta instrumentation missing: {method}/{name}")
        require(set(fit_ids(impl)) - normal, "Beta diagnostic FIT field missing")
        require(not (set(fit_ids(impl)) & normal), "Beta diagnostic FIT ID collides with normal activity")


def validate(root=ROOT):
    root = Path(root)
    contract = json.loads((root / "tests/build_config/contract.json").read_text())
    require(contract["schema_version"] == 1, "Unsupported contract schema")
    require(set(contract["variants"]) == {"prod", "beta"}, "Expected prod and beta contracts")
    specs = contract["variants"]
    require(uuid.UUID(specs["prod"]["application_id"]) != uuid.UUID(specs["beta"]["application_id"]),
            "Contract application IDs must be distinct")
    devices = []
    for variant, spec in specs.items():
        jungle(root, spec)
        devices.append(manifest(root, spec))
        source(root, contract, variant)
        script = "build.sh" if variant == "prod" else "build-beta.sh"
        words = shlex.split((root / script).read_text(), comments=True)
        flags = [words[i+1] for i, w in enumerate(words[:-1]) if w == "-f"]
        require(flags == [spec["jungle"]], f"{script}: incorrect compiler Jungle selection")
    require(devices[0] == devices[1], "Production/beta device lists differ")
    resource_ids = []
    for path in (root / "resources").rglob("*.xml"):
        tree = ET.parse(path)
        resource_ids.extend(int(f.attrib["id"]) for f in tree.iter("fitField"))
    require(set(resource_ids) == set(contract["normal_fit_ids"]) and
            len(resource_ids) == len(set(resource_ids)), "Unclassified or missing shared FIT resources")
    # Device/resource directories add implicit SDK selection: unsupported until modeled.
    require(not list(root.glob("source-*")) and not list(root.glob("resources-*")),
            "Unsupported implicit device source/resource override")
    return contract


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--variant", choices=("prod", "beta"))
    parser.add_argument("--print-jungle", action="store_true",
                        help="Validate both variants, then emit only the selected Jungle path")
    args = parser.parse_args(argv)
    if args.print_jungle and not args.variant:
        parser.error("--print-jungle requires --variant")
    try:
        contract = validate(args.root)
    except (Invalid, OSError, ValueError, KeyError, TypeError, ET.ParseError) as exc:
        print(f"Build contract FAILED: {exc}", file=sys.stderr)
        return 1
    if args.print_jungle:
        print(contract["variants"][args.variant]["jungle"])
    else:
        print("Build contract passed: production and beta")
    return 0


if __name__ == "__main__":
    sys.exit(main())
