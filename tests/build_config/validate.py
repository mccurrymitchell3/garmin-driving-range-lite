"""Static contract checks for the repository's supported Jungle/Monkey C layout.

Not a Monkey C compiler: checks selection, declaration boundaries, known logging
APIs and FIT field declarations. Unsupported Jungle syntax fails closed.
"""
import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
import sys
import uuid
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
NS = {"iq": "http://www.garmin.com/xml/connectiq"}


class ValidationError(Exception):
    pass


def require(condition, message):
    if not condition:
        raise ValidationError(message)


def jungle_settings(path):
    settings = {}
    for number, line in enumerate(path.read_text().splitlines(), 1):
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        key, sep, value = line.partition("=")
        key, value = key.strip(), value.strip()
        require(sep and key in {"project.manifest", "base.excludeAnnotations"} and value,
                f"{path.name}:{number}: unsupported Jungle setting; review effective build selection")
        require(key not in settings, f"{path.name}:{number}: duplicate {key}")
        settings[key] = value
    return settings


def ids(parent, tag, label):
    values = [item.get("id") for item in parent.findall(tag, NS)]
    require(values and all(values) and len(set(values)) == len(values),
            f"{label}: missing or duplicate IDs")
    return set(values)


def manifest(path, spec):
    root = ET.parse(path).getroot()
    apps = root.findall("iq:application", NS)
    require(len(apps) == 1, f"{path.name}: expected one application")
    app = apps[0]
    require(uuid.UUID(app.get("id", "")) == uuid.UUID(spec["app_id"]),
            f"{path.name}: application ID does not match contract")
    return (ids(app, "iq:products/iq:product", path.name + " products"),
            ids(app, "iq:permissions/iq:uses-permission", path.name + " permissions"),
            {k: v for k, v in app.attrib.items() if k != "id"})


# Preserve string literals as single tokens; comments never satisfy checks.
TOKEN = re.compile(r'//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|[A-Za-z_]\w*|\d+|[^\s]')


def tokens(text):
    return [m.group() for m in TOKEN.finditer(text)
            if not m.group().startswith(("//", "/*"))]


def contains(seq, pattern):
    return any(seq[i:i + len(pattern)] == pattern for i in range(len(seq)))


def closing(seq, start, left="{", right="}"):
    depth = 0
    for i in range(start, len(seq)):
        if seq[i] == left:
            depth += 1
        elif seq[i] == right:
            depth -= 1
            if depth == 0:
                return i
    raise ValidationError(f"Unbalanced {left}{right} in Monkey C declaration")


@dataclass
class Declaration:
    path: str
    kind: str
    name: str
    annotations: set
    header: list
    body: list

    def selected(self, excluded):
        return excluded not in self.annotations


def declarations(path, root):
    seq = tokens(path.read_text())
    result = []
    i = 0
    label = str(path.relative_to(root))
    while i < len(seq):
        annotation = set()
        while seq[i:i+2] == ["(", ":"]:
            end = closing(seq, i, "(", ")")
            annotation.update(seq[j+1] for j in range(i, end) if seq[j] == ":")
            i = end + 1
        start = i
        while i < len(seq) and seq[i] not in ("{", ";"):
            i += 1
        require(i < len(seq), f"{label}: incomplete top-level declaration")
        header = seq[start:i]
        if seq[i] == ";":
            body = []
            i += 1
        else:
            end = closing(seq, i)
            body = seq[i+1:end]
            i = end + 1
        # Variant annotations on members are not modeled by this validator.
        require(not any(contains(body, ["(", ":", name]) for name in ("beta", "production")),
                f"{label}: use top-level variant annotations; nested selection is unsupported")
        kind, name = "", ""
        for keyword in ("class", "function"):
            if keyword in header:
                pos = header.index(keyword)
                kind, name = keyword, header[pos+1]
                break
        result.append(Declaration(label, kind, name, annotation, header, body))
    return result


def methods(decl):
    """Extract top-level methods of diagnostics classes, ignoring nested blocks."""
    result = {}
    seq = decl.body
    i = 0
    while i < len(seq):
        if seq[i] == "function":
            name = seq[i+1]
            start = seq.index("{", i)
            end = closing(seq, start)
            require(name not in result, f"{decl.name}: duplicate method {name}")
            result[name] = seq[start+1:end]
            i = end + 1
        elif seq[i] == "{":
            i = closing(seq, i) + 1
        else:
            i += 1
    return result


def fit_fields(decl):
    """Resolve literal field IDs or integer constants in the same declaration."""
    seq = decl.header + decl.body
    constants = {}
    for i in range(len(seq)-4):
        if seq[i] == "const" and seq[i+2] == "=" and seq[i+3].isdigit():
            constants[seq[i+1]] = seq[i+3]
    fields = []
    for i in range(len(seq)-1):
        if seq[i:i+2] != ["createField", "("]:
            continue
        args = seq[i+2:i+6]
        require(len(args) == 4 and args[0].startswith('"') and args[1] == "," and args[3] == ",",
                f"{decl.path}: createField requires a literal name and reviewable field ID")
        field_id = constants.get(args[2], args[2])
        require(field_id.isdigit(), f"{decl.path}: unresolved FIT field ID {args[2]}")
        fields.append((str(int(field_id)), json.loads(args[0])))
    return fields


def capability(decl, name):
    seq = decl.body + decl.header
    if name == "sensor_logging":
        return (contains(seq, ["new", "SensorLogging", ".", "SensorLogger", "("])
                and contains(seq, [":", "sensorLogger", "]", "="])
                and contains(seq, [":", "accelerometer", "=", ">", "{", ":", "enabled", "=", ">", "true"]))
    if name == "console_logging":
        return any(contains(seq, [method, "("]) for method in ("println", "print"))
    if name == "diagnostic_fit_field":
        return bool(fit_fields(decl)) and contains(seq, ["setData", "("])
    raise ValidationError(f"Unknown beta capability: {name}")


def unique(decls, kind, name):
    matches = [d for d in decls if d.kind == kind and d.name == name]
    require(len(matches) == 1, f"Expected exactly one selected {kind} {name}")
    return matches[0]


def validate_sources(root, contract):
    all_decls = [d for path in sorted((root / "source").rglob("*.mc"))
                 for d in declarations(path, root)]
    require(all_decls, "No Monkey C source declarations found")
    normal_fields = set(contract["production_fit_fields"].items())
    base_name = contract["diagnostics_base"]
    hooks = set(contract["shared_hooks"])
    factory_name = contract["diagnostics_factory"]
    for variant, spec in contract["variants"].items():
        selected = [d for d in all_decls if d.selected(spec["exclude_annotation"])]
        base = unique(selected, "class", base_name)
        implementation = unique(selected, "class", spec["diagnostics_class"])
        factory = unique(selected, "function", factory_name)
        annotation = "production" if variant == "prod" else "beta"
        require(not base.annotations.intersection({"production", "beta"}),
                f"{base_name}: diagnostics base must be shared")
        require(annotation in implementation.annotations and annotation in factory.annotations,
                f"{variant}: diagnostics implementation and factory must be variant annotated")
        require(contains(implementation.header, ["extends", base_name]),
                f"{variant}: implementation must extend {base_name}")
        require(factory.body == ["return", "new", implementation.name, "(", ")", ";"],
                f"{variant}: factory must construct {implementation.name}")
        base_methods = methods(base)
        require(hooks | {"initialize"} <= base_methods.keys() and not any(base_methods.values()),
                f"{base_name}: shared diagnostics methods must remain no-ops")
        view = unique(selected, "class", "RangeView")
        require(contains(view.body, [factory_name, "(", ")"]),
                f"{variant}: RangeView must use diagnostics factory")
        for hook in hooks:
            require(contains(view.body, ["_diagnostics", ".", hook, "("]),
                    f"{variant}: RangeView missing diagnostics hook {hook}")
        fields = set()
        for decl in selected:
            fields.update(fit_fields(decl))
            if variant == "prod":
                require(not {"SensorLogging", "SensorLogger", "sensorLogger"} & set(decl.body),
                        f"{decl.path}: production contains sensor logging")
                require(not capability(decl, "console_logging"),
                        f"{decl.path}: production contains console logging")
            # A SensorLogging import without usage is harmless in the current
            # shared file; alias imports are not supported by this check.
            if variant == "prod" and "SensorLogging" in decl.header:
                require(decl.header == ["import", "Toybox", ".", "SensorLogging"],
                        f"{decl.path}: unsupported production SensorLogging reference")
        require(len({i for i, _ in fields}) == len(fields), f"{variant}: conflicting FIT field IDs")
        require(normal_fields <= fields, f"{variant}: normal FIT fields missing")
        if variant == "prod":
            require(fields == normal_fields, f"prod: unapproved FIT fields {sorted(fields-normal_fields)}")
            require(methods(implementation) == {"initialize": [base_name, ".", "initialize", "(", ")", ";"]},
                    "prod: diagnostics implementation must remain a no-op")
        else:
            beta_decls = [d for d in selected if "beta" in d.annotations]
            for cap in contract["beta_required_capabilities"]:
                require(any(capability(d, cap) for d in beta_decls),
                        f"beta: missing {cap} in beta-only diagnostics")
            extra = fields - normal_fields
            require(extra and not ({i for i, _ in extra} & {i for i, _ in normal_fields}),
                    "beta: missing additional FIT field or diagnostic field ID overlaps production")
            implemented = methods(implementation)
            require(hooks <= implemented.keys() and all(implemented[h] for h in hooks),
                    "beta: missing or empty diagnostics hook implementation")
    for path in (root / "resources").rglob("*.xml"):
        for field in ET.parse(path).getroot().iter("fitField"):
            require(field.get("id") in contract["production_fit_fields"],
                    f"{path.name}: unapproved shared FIT field resource")


def validate(root, variant=None, jungle=None):
    contract = json.loads((root / "tests/build_config/contract.json").read_text())
    specs = contract["variants"]
    require(set(specs) == {"prod", "beta"}, "Contract must define prod and beta")
    require(uuid.UUID(specs["prod"]["app_id"]) != uuid.UUID(specs["beta"]["app_id"]),
            "Contract application IDs must be distinct")
    require(specs["prod"]["exclude_annotation"] == "beta" and
            specs["beta"]["exclude_annotation"] == "production", "Contract exclusions are reversed")
    if variant is not None:
        require(jungle == specs[variant]["jungle"], f"{variant}: export selected wrong Jungle: {jungle}")
    data = {}
    for name, spec in specs.items():
        settings = jungle_settings(root / spec["jungle"])
        require(settings.get("project.manifest") == spec["manifest"],
                f"{name}: incorrect project.manifest")
        require(settings.get("base.excludeAnnotations") == spec["exclude_annotation"],
                f"{name}: incorrect base.excludeAnnotations")
        data[name] = manifest(root / settings["project.manifest"], spec)
    prod_devices, prod_permissions, prod_attrs = data["prod"]
    beta_devices, beta_permissions, beta_attrs = data["beta"]
    required = set(contract["shared_required_permissions"])
    beta_only = set(contract["beta_only_permissions"])
    require(beta_only and not required & beta_only, "Contract permissions overlap or are empty")
    require(required <= prod_permissions, "prod: missing shared activity permissions")
    require(not prod_permissions & beta_only, "prod: beta-only permission present")
    require(beta_permissions == prod_permissions | beta_only,
            "beta: permissions must equal production plus approved beta-only permissions")
    require(prod_devices == beta_devices, "Manifest device lists differ")
    require(prod_attrs == beta_attrs, "Manifest application attributes differ")
    validate_sources(root, contract)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--variant", choices=("prod", "beta"))
    parser.add_argument("--jungle")
    args = parser.parse_args()
    if (args.variant is None) != (args.jungle is None):
        parser.error("--variant and --jungle must be provided together")
    try:
        validate(args.root.resolve(), args.variant, args.jungle)
    except (ValidationError, OSError, ValueError, ET.ParseError, KeyError, IndexError, TypeError) as exc:
        print(f"Build configuration validation FAILED: {exc}", file=sys.stderr)
        return 1
    print("Build configuration validation passed (production and beta).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
