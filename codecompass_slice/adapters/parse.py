"""Tree-sitter extraction, with a JSON boundary between parsing and linking."""

from __future__ import annotations

import re
from functools import lru_cache
from hashlib import sha256
from importlib import import_module

JS = frozenset({"javascript", "typescript"})
C = frozenset({"c", "cpp"})
LANGUAGES = JS | C | {"java", "go"}
_KINDS = {
    "class_declaration": "class",
    "abstract_class_declaration": "class",
    "interface_declaration": "interface",
    "record_declaration": "record",
    "enum_declaration": "enum",
    "enum_specifier": "enum",
    "class_specifier": "class",
    "struct_specifier": "struct",
    "union_specifier": "union",
    "type_alias_declaration": "type",
    "type_spec": "type",
    "type_alias": "type",
    "namespace_definition": "namespace",
    "internal_module": "namespace",
    "function_declaration": "function",
    "generator_function_declaration": "function",
    "method_definition": "method",
    "method_declaration": "method",
    "constructor_declaration": "constructor",
    "method_signature": "method",
}
_JS_FUNCTIONS = {"arrow_function", "function_expression", "generator_function"}
_ID = re.compile(r"(?:[\w$#]+)(?:\.[\w$#]+)*\Z")


@lru_cache(maxsize=8)
def _grammar(lang, tsx):
    from tree_sitter import Language

    module = import_module("tree_sitter_" + lang)
    factory = ("language_tsx" if tsx else "language_typescript") if lang == "typescript" else "language"
    return Language(getattr(module, factory)())


def _text(node):
    return node.text.decode("utf-8") if node is not None else ""


def _get(node, key):
    return node.child_by_field_name(key) if node is not None else None


def _name(node):
    return _text(_get(node, "name"))


def _dotted(node):
    return re.sub(r"\s*(?:::|->|\?\.|\.)\s*", ".", _text(node))


def _literal(node):
    raw = _text(node)
    if len(raw) >= 2 and raw[0] in "'\"`<" and raw[-1] == (">" if raw[0] == "<" else raw[0]):
        return raw[1:-1]
    return ""


def _direct(node, kind):
    return next((child for child in node.named_children if child.type == kind), None)


def _require(node):
    if node is None or node.type != "call_expression" or _text(_get(node, "function")) != "require":
        return ""
    args = _get(node, "arguments")
    return _literal(args.named_children[0]) if args and args.named_child_count == 1 else ""


def _field_names(node):
    """Bindings, not property names, in object destructuring and named imports."""
    result = {}
    if node is None:
        return result
    for child in node.named_children:
        if child.type == "import_specifier":
            if _text(child).startswith("type "):
                continue
            result[_text(_get(child, "alias")) or _name(child)] = _name(child)
        elif child.type == "pair_pattern":
            result[_text(_get(child, "value"))] = _text(_get(child, "key"))
        elif child.type == "shorthand_property_identifier_pattern":
            result[_text(child)] = _text(child)
    return result


def _import(node, lang):
    kind = node.type
    bindings = {}
    if kind == "import_statement" and lang in JS:
        module = _literal(_get(node, "source"))
        clause = _direct(node, "import_clause")
        if clause and not _text(node).startswith("import type "):
            for item in clause.named_children:
                if item.type == "identifier":
                    bindings[_text(item)] = "default"
                elif item.type == "namespace_import":
                    bindings[_text(item.named_children[-1])] = "*"
                elif item.type == "named_imports":
                    bindings.update(_field_names(item))
    elif kind == "export_statement" and _get(node, "source"):
        module = _literal(_get(node, "source"))
    elif kind == "call_expression" and lang in JS:
        module = _require(node)
        if not module:
            return None
        parent = node.parent
        member = "*"
        if parent.type == "member_expression" and _get(parent, "object") == node:
            member = _text(_get(parent, "property"))
            parent = parent.parent
        if parent.type == "variable_declarator":
            ident = _get(parent, "name")
            bindings = {_text(ident): member} if ident.type == "identifier" else _field_names(ident)
    elif kind == "import_spec" and lang == "go":
        module = _literal(_get(node, "path"))
        bindings = {_name(node): "*"}
    elif kind == "preproc_include" and lang in C:
        file = _get(node, "path")
        if file is None or file.type == "system_lib_string":
            return None
        module = _literal(file)
    elif kind == "import_declaration" and lang == "java":
        parts = [child for child in node.named_children if child.type in {"scoped_identifier", "identifier"}]
        if not parts:
            return None
        module = _dotted(parts[0])
        static = any(x.type == "static" for x in node.children)
        wildcard = bool(_direct(node, "asterisk"))
        if static:
            member = "*"
            if not wildcard:
                module, _, member = module.rpartition(".")
            bindings[member] = member
        else:
            bindings["*" if wildcard else module.split(".")[-1]] = ""
    else:
        return None
    if module:
        return dict(module=module, bindings=bindings, line=node.start_point.row + 1)
    return None


def _declarator(node):
    current = _get(node, "declarator")
    while current and current.type not in {
        "identifier",
        "qualified_identifier",
        "field_identifier",
        "operator_name",
        "destructor_name",
        "type_identifier",
    }:
        current = _get(current, "declarator")
    return _dotted(current)


def _symbol(node, lang, owner):
    kind = _KINDS.get(node.type)
    name = _name(node) if kind else ""
    receiver = ""
    if lang in JS:
        if node.type in {"variable_declarator", "public_field_definition", "field_definition", "pair"}:
            value = _get(node, "value")
            name = _text(_get(node, "name") or _get(node, "property") or _get(node, "key"))
            if value and value.type in _JS_FUNCTIONS:
                kind = "function" if node.type == "variable_declarator" else "method"
            elif value and value.type == "object" and node.type == "variable_declarator":
                kind = "object"
            elif value and value.type == "class":
                kind = "class"
        elif node.type == "assignment_expression" and _get(node, "right").type in _JS_FUNCTIONS:
            left = _dotted(_get(node, "left"))
            if left.startswith(("exports.", "module.exports.")) or left == "module.exports":
                kind = "function"
                name = "default" if left == "module.exports" else left.split(".")[-1]
        elif (
            node.type == "export_statement"
            and _get(node, "value")
            and _get(node, "value").type in _JS_FUNCTIONS | {"class"}
        ):
            kind = "class" if _get(node, "value").type == "class" else "function"
            name = "default"
    elif lang in C:
        if node.type == "function_definition":
            name = _declarator(node)
            kind = "method" if owner and owner["kind"] in {"class", "struct"} else "function"
        elif node.type in {"declaration", "field_declaration"}:
            decl = _get(node, "declarator")
            if decl and decl.type == "function_declarator":
                name, kind = _declarator(node), "prototype"
        elif node.type == "type_definition":
            name, kind = _declarator(node), "type"
    elif lang == "go":
        if node.type == "type_spec":
            kind = {"struct_type": "struct", "interface_type": "interface"}.get(_get(node, "type").type, "type")
        elif node.type == "method_declaration":
            param = _direct(_get(node, "receiver"), "parameter_declaration")
            if param is None:
                return None
            receiver = _name(param)
            typ = _text(_get(param, "type")).lstrip("*").split("[")[0]
            name = typ + "." + name
    if not kind or not name:
        return None
    return kind, name, receiver


def _record(path, lang, node, decl, owner, raw):
    kind, full, receiver = decl
    qname = (owner["qualified_name"] + "." if owner else "") + full
    ident = f"{lang}:{path}:{node.start_byte}::{qname}"
    value = _get(node, "value") or _get(node, "right")
    body = _get(node, "body") or _get(value, "body")
    params = _get(node, "parameters") or _get(value, "parameters")
    end = min(node.start_byte + 500, body.start_byte if body else node.end_byte)
    signature = raw[node.start_byte:end].decode("utf-8", "ignore").strip()
    return dict(
        id=ident,
        name=full.split(".")[-1],
        qualified_name=qname,
        kind=kind,
        line_start=node.start_point.row + 1,
        line_end=node.end_point.row + int(node.end_point.column > 0),
        byte_start=node.start_byte,
        byte_end=node.end_byte,
        signature=signature,
        receiver=receiver,
        owner=owner["id"] if owner else None,
        arity=params.named_child_count if params and lang == "java" and "..." not in _text(params) else None,
    )


def _exports(node, exports):
    if node.type == "export_statement" and not _get(node, "source"):
        clause = _direct(node, "export_clause")
        if clause:
            for item in clause.named_children:
                if item.type == "export_specifier":
                    exports[_text(_get(item, "alias")) or _name(item)] = _name(item)
        value = _get(node, "value")
        if value and value.type == "identifier":
            exports["default"] = _text(value)
    elif node.type == "assignment_expression":
        left = _dotted(_get(node, "left"))
        if not left.startswith(("module.exports.", "exports.")) and left != "module.exports":
            return
        right = _get(node, "right")
        if right.type == "object":
            for entry in right.named_children:
                if entry.type == "pair":
                    exports[_text(_get(entry, "key"))] = _text(_get(entry, "value"))
                elif entry.type == "shorthand_property_identifier":
                    exports[_text(entry)] = _text(entry)
        else:
            public = "default" if left == "module.exports" else left.split(".")[-1]
            exports[public] = _text(right) if right.type == "identifier" else public


def _call(node, lang):
    if node.type == "method_invocation":
        obj = _get(node, "object")
        return (_dotted(obj) + "." if obj else "") + _name(node)
    if node.type == "object_creation_expression":
        return _dotted(_get(node, "type"))
    if node.type == "new_expression":
        return _dotted(_get(node, "constructor"))
    fn = _get(node, "function")
    if fn and fn.type in {"template_function", "generic_function"}:
        fn = _get(fn, "name") or _get(fn, "function")
    return _dotted(fn)


def _binding(node, lang):
    if node.type in {"formal_parameter", "required_parameter", "optional_parameter", "parameter_declaration"}:
        return _name(node) or _text(_get(node, "pattern")) or _declarator(node)
    if node.type == "identifier" and (
        node.parent.type == "formal_parameters" or _get(node.parent, "parameter") == node
    ):
        return _text(node)
    if node.type == "variable_declarator" and not _require(_get(node, "value")):
        v = _get(node, "value")
        if not v or not _require(_get(v, "object")):
            return _name(node)
    if node.type == "var_spec" and lang == "go":
        return _name(node)
    if node.type == "short_var_declaration":
        return _text(_get(node, "left"))
    if node.type == "declaration" and lang in C:
        return _declarator(node)
    return ""


_DORY_CPP_MACROS = {
    "viewer/dory-native/full/bridge.cpp": (
        "218003bc9b762d41c96c897047d0296828fad516f9fcd13c5a1b466fc4e1cdf8",
        (b"EM_JS(void, load_progress, (float value), { Module['progress'](value); });",),
    ),
    "viewer/dory-native/wasm/action.cpp": (
        "4aa0f85c41d07c1a2d9258cbeade6a31c9d837005e2fe0fa5e51570f8e0caec7",
        (b"LIBLLAMA_VERSION",),
    ),
    "viewer/dory-native/wasm/messages.hpp": (
        "41e0d8d9cf566dedd45b99670794f9a73783843fdb5ad265860bb3165cbc4697",
        (
            b'GLUE_HANDLER("dgdn_req")', b"GLUE_FIELD(raw, frame)",
            b'GLUE_HANDLER("dgdn_res")', b"GLUE_FIELD(str, event)", b"GLUE_FIELD(raw, record)",
        ),
    ),
}


def _dory_cpp_view(path, raw):
    spec = _DORY_CPP_MACROS.get(path)
    if not spec or sha256(raw).hexdigest() != spec[0]:
        return raw
    view = raw
    for token in spec[1]:
        if view.count(token) != 1 or b"\n" in token:
            return raw
        masked = view.replace(token, b" " * len(token), 1)
        if len(masked) != len(view):
            return raw
        view = masked
    return view


def parse_file(path, language, source):
    """Parse one UTF-8 file. All ranges refer to the unmodified byte stream."""
    if language not in LANGUAGES:
        raise ValueError(f"unsupported_language:{language}")
    result = dict(
        path=path,
        language=language,
        package="",
        imports=[],
        symbols=[],
        calls=[],
        exports={},
        aliases=[],
        bindings=[],
        parse_errors=[],
    )
    try:
        from tree_sitter import Parser

        parser = Parser(_grammar(language, path.lower().endswith(".tsx")))
    except (ImportError, AttributeError, ValueError, OSError):
        result["parse_errors"].append(f"{path}:parser_unavailable:{language}")
        return result
    raw = source.encode("utf-8") if isinstance(source, str) else source
    root = parser.parse(raw).root_node
    if language == "cpp" and root.has_error:
        view = _dory_cpp_view(path, raw)
        if view != raw:
            root = parser.parse(view).root_node
    if root.has_error:
        pending = [root]
        while pending:
            node = pending.pop()
            if node.is_error or node.is_missing:
                break
            pending.extend(reversed([c for c in node.children if c.has_error]))
        result["parse_errors"].append(f"{path}:syntax_error:{node.start_point.row + 1}")
        return result
    stack = [(root, None)]
    while stack:
        node, owner = stack.pop()
        scope = owner["id"] if owner else None
        if node.type in {"package_declaration", "package_clause"}:
            result["package"] = _dotted(node.named_children[-1])
        imported = _import(node, language)
        if imported:
            imported["scope"] = scope
            result["imports"].append(imported)
        if language in JS:
            _exports(node, result["exports"])
        if node.type in {"namespace_alias_definition", "using_declaration", "alias_declaration"}:
            target = _dotted(node.named_children[-1])
            if "using namespace" not in _text(node):
                result["aliases"].append(dict(name=_name(node) or target.split(".")[-1], target=target, scope=scope))
        if language in JS and node.type == "variable_declarator" and node.parent.type == "lexical_declaration":
            value = _get(node, "value")
            if value and value.type in {"identifier", "member_expression"} and node.parent.children[0].type == "const":
                alias = _name(node)
                target = _dotted(value)
                if _ID.fullmatch(target) and _ID.fullmatch(alias):
                    result["aliases"].append(dict(name=alias, target=target, scope=scope))
        decl = _symbol(node, language, owner)
        if decl:
            symbol = _record(path, language, node, decl, owner, raw)
            result["symbols"].append(symbol)
            if language in JS:
                parent = node.parent
                if parent and parent.type in {"lexical_declaration", "variable_declaration"}:
                    parent = parent.parent
                if parent and parent.type == "export_statement":
                    public = "default" if any(c.type == "default" for c in parent.children) else symbol["name"]
                    result["exports"][public] = symbol["qualified_name"]
                if node.type == "export_statement":
                    result["exports"]["default"] = symbol["qualified_name"]
            owner = symbol
        elif language == "go" and node.type == "method_declaration":
            result["parse_errors"].append(f"{path}:invalid_receiver:{node.start_point.row + 1}")
            continue
        elif bound := _binding(node, language):
            if (
                node.type == "variable_declarator"
                and result["aliases"]
                and result["aliases"][-1]["name"] == bound
                and result["aliases"][-1]["scope"] == scope
            ):
                bound = ""
            for ident in bound.split(","):
                if not ident.strip():
                    continue
                result["bindings"].append(dict(name=ident.strip(), scope=scope))
        if not imported and node.type in {
            "call_expression",
            "method_invocation",
            "object_creation_expression",
            "new_expression",
        }:
            name = _call(node, language)
            args = _get(node, "arguments")
            result["calls"].append(
                dict(
                    caller=scope,
                    name=name if _ID.fullmatch(name) else "",
                    line=node.start_point.row + 1,
                    byte_start=node.start_byte,
                    byte_end=node.end_byte,
                    arity=args.named_child_count if args else None,
                )
            )
        stack.extend((child, owner) for child in reversed(node.named_children))
    return result
