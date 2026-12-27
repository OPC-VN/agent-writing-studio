"""Mọi lệnh trong `skills/` và `commands/` chạy được từ thư mục bất kỳ.

Agent chạy lệnh đúng theo chữ, và khi cài dạng plugin thì nó đứng ở thư mục của người dùng. Một lệnh
được tính là **chỗ gọi** khi có chữ `python` trước đường `*.py`, hoặc đường `*.py` có tham số `--…`
theo sau, hoặc là `station_resolve.py` kèm lệnh con. Chỗ gọi phải:

1. mở bằng `python "<gốc_plugin>/…"` — mọi đoạn mở bằng `python*` hay `py` mà có `*.py` cũng vậy;
2. trỏ tới script có thật trong repo;
3. đủ tham số bắt buộc, không thừa và không lạ, giá trị nằm trong `choices`, so với `add_argument`
   trong mã (đọc bằng `ast`). Khoá của `station_resolve.py slot` so với `slots` trong tệp khai trạm.

Chỉ nhắc tên script, không kèm tham số, thì không tính. `<gốc_plugin>` được giải nghĩa ở `list.md`.
"""

import ast
import json
import re
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
PLACEHOLDER = "<gốc_plugin>/"
MARKDOWN = sorted([*ROOT.glob("skills/**/*.md"), *ROOT.glob("commands/*.md")])
SCRIPTS = {
    path.name: path
    for pattern in ("*.py", "scripts/*.py", "shared/scripts/*.py", "skills/**/scripts/*.py")
    for path in ROOT.glob(pattern)
}

SLOT_KEYS = json.loads((ROOT / "workspace.station.json").read_text(encoding="utf-8"))["slots"]
INTERPRETER = re.compile(r"(?:python[\d.]*|py)\s")

FENCE = re.compile(r"^[ \t]*```[^\n]*\n(.*?)^[ \t]*```", re.DOTALL | re.MULTILINE)
SPAN = re.compile(r"`([^`]+)`")
SCRIPT_REF = re.compile(
    r'(?P<python>\bpython3?\s+(?:-B\s+|-X\s+utf8\s+)*)?(?P<quote>"?)'
    r'(?P<path>(?:<gốc_plugin>)?[\w./\\-]*\w\.py)(?P=quote)'
)


def chunks(text):
    """Trả đoạn văn cùng cờ cho biết đoạn đó nằm trong Markdown mã."""
    for block in FENCE.findall(text):
        for line in re.sub(r"\\\n[ \t]*", " ", block).splitlines():
            yield re.sub(r"\s#\s.*$", "", line), True
    for paragraph in re.split(r"\n[ \t]*\n", FENCE.sub("\n", text)):
        for span in SPAN.findall(paragraph):
            yield " ".join(span.split()), True
        yield " ".join(SPAN.sub(" ` ", paragraph).split()), False


def constant(node):
    return node.value if isinstance(node, ast.Constant) else None


def constants(node, names):
    """Danh sách giá trị của `choices`: viết tại chỗ hoặc là hằng ở đầu file."""
    if isinstance(node, (ast.Tuple, ast.List)):
        return [constant(item) for item in node.elts]
    return names.get(getattr(node, "id", None))


def interface(path):
    """Lệnh con và tham số mà một script khai."""
    subcommands, arguments = [], []
    tree = ast.parse(path.read_text(encoding="utf-8"))
    names = {
        node.targets[0].id: constants(node.value, {})
        for node in tree.body
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name)
    }

    def walk(node, loop_values, only):
        if isinstance(node, ast.For) and isinstance(node.iter, (ast.Tuple, ast.List)):
            loop_values = [constant(item) for item in node.iter.elts]
        if isinstance(node, ast.If):
            test = node.test
            if isinstance(test, ast.Compare) and isinstance(test.ops[0], ast.Eq):
                only = constant(test.comparators[0]) or only
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            keywords = {item.arg: constant(item.value) for item in node.keywords}
            if node.func.attr == "add_parser":
                name = constant(node.args[0])
                subcommands.extend([name] if name else loop_values)
            elif node.func.attr == "add_argument":
                name = constant(node.args[0])
                arguments.append({
                    "name": name,
                    "only": only,
                    "switch": keywords.get("action") in ("store_true", "store_false"),
                    "optional": keywords.get("nargs") in ("?", "*"),
                    "many": keywords.get("nargs") in ("*", "+"),
                    "choices": constants(
                        next((item.value for item in node.keywords if item.arg == "choices"), None), names
                    ),
                    "required": bool(keywords.get("required"))
                    or (not name.startswith("-") and keywords.get("nargs") not in ("?", "*")),
                })
        for child in ast.iter_child_nodes(node):
            walk(child, loop_values, only)

    walk(tree, [], None)
    return subcommands, arguments


def unknown_value(value, choices):
    """Chỗ thay (`<slug>`, `…`) thì chưa có giá trị để so."""
    value = value.strip("\"'")
    if choices is None or "<>" in value or value == "…" or value in choices:
        return []
    return [f"giá trị lạ {value}"]


def argument_tokens(rest):
    arguments = re.sub(r"<[^<>]*>", "<>", rest.split("`")[0])
    return re.findall(r'''(?:[^\s"']|"[^"]*"|'[^']*')+''', arguments)


def argument_problems(script, rest):
    subcommands, arguments = interface(script)
    tokens = argument_tokens(rest)
    command = None
    if subcommands:
        if not tokens or tokens[0] not in subcommands:
            return ["thiếu lệnh con"]
        command = tokens.pop(0)
    arguments = [item for item in arguments if item["only"] in (None, command)]
    flags = {item["name"]: item for item in arguments if item["name"].startswith("-")}
    positionals, given, problems = [], set(), []
    while tokens:
        token = tokens.pop(0)
        if not token.startswith("--"):
            positionals.append(token)
            continue
        name, equals, value = token.partition("=")
        if name not in flags:
            problems.append(f"tham số lạ {name}")
        elif not flags[name]["switch"] and not equals:
            if tokens and not tokens[0].startswith("--"):
                problems += unknown_value(tokens.pop(0), flags[name]["choices"])
            elif not flags[name]["optional"]:
                problems.append(f"{name} thiếu giá trị")
                continue
        elif equals:
            problems += unknown_value(value, flags[name]["choices"])
        given.add(name)
    problems += [f"thiếu {name}" for name, item in flags.items() if item["required"] and name not in given]
    declared = [item for item in arguments if not item["name"].startswith("-")]
    needed = [item["name"] for item in declared if item["required"]]
    problems += [f"thiếu tham số {name}" for name in needed[len(positionals):]]
    if not any(item["many"] for item in declared):
        problems += [f"thừa tham số {value}" for value in positionals[len(declared):]]
    for item, value in zip(declared, positionals):
        problems += unknown_value(value, item["choices"])
    if script.name == "station_resolve.py" and command == "slot":
        for value in positionals[:1]:
            problems += unknown_value(value, SLOT_KEYS)
    return problems


def calls_in(chunk, in_code):
    """(khớp đường script, phần tham số) của từng chỗ gọi trong một đoạn."""
    found = list(SCRIPT_REF.finditer(chunk))
    for index, match in enumerate(found):
        end = found[index + 1].start() if index + 1 < len(found) else len(chunk)
        rest = chunk[match.end():end]
        starts_code = in_code and not chunk[:match.start()].strip()
        if match["python"] or has_argument_start(match["path"], rest, starts_code):
            yield match, rest


def has_argument_start(path, rest, starts_code):
    tokens = argument_tokens(rest)
    if not tokens:
        return False
    first = tokens[0].strip("\"'")
    if first.startswith("--"):
        return True
    script = SCRIPTS.get(Path(path).name)
    if script is None:
        return False
    subcommands, arguments = interface(script)
    if subcommands:
        return first in subcommands
    if not any(not item["name"].startswith("-") for item in arguments):
        return False
    if starts_code and rest[:1].isspace():
        return True
    return first == "<>" or bool(re.fullmatch(r"[^ ]+\.(?:md|docx|txt|json|jsonl|yaml|yml)", first)) or any(
        token.startswith("--") for token in tokens[1:]
    )


def calls(text):
    for chunk, in_code in chunks(text):
        yield from calls_in(chunk, in_code)


def opens_wrong(chunk):
    """Mở bằng trình thông dịch và có `*.py` nhưng không đúng dạng chạy được từ mọi thư mục."""
    command = chunk.strip().removeprefix("$ ")
    return bool(
        INTERPRETER.match(command)
        and re.search(r"\.py\b", command)
        and not command.startswith(f'python "{PLACEHOLDER}')
    )


def problems_in(text, name="mẫu.md"):
    found = []
    for chunk, in_code in chunks(text):
        reported = len(found)
        for match, rest in calls_in(chunk, in_code):
            path = match["path"]
            mention = f"{path} {' '.join(rest.split()[:1])}".strip()
            reasons = []
            if not (match["python"] and match["quote"] and path.startswith(PLACEHOLDER)):
                reasons.append('thiếu python "<gốc_plugin>/…"')
            if path.startswith(PLACEHOLDER):
                script = ROOT / path[len(PLACEHOLDER):]
            else:
                script = SCRIPTS.get(Path(path).name, ROOT / path)
            if script.is_file():
                reasons += argument_problems(script, rest)
            else:
                reasons.append("script không tồn tại")
            if reasons:
                found.append(f"{name}: {mention} → {', '.join(reasons)}")
        if opens_wrong(chunk) and len(found) == reported:
            found.append(f'{name}: {chunk.strip()} → thiếu python "<gốc_plugin>/…"')
    return found


class RunnableCommandTests(unittest.TestCase):
    def test_every_call_in_skills_and_commands_runs_from_any_directory(self):
        found, total = [], 0
        for path in MARKDOWN:
            text = path.read_text(encoding="utf-8")
            total += sum(1 for _ in calls(text))
            found += problems_in(text, path.relative_to(ROOT).as_posix())
        self.assertGreaterEqual(total, 20, "quét gần như rỗng thì ca này luôn xanh")
        self.assertEqual(found, [], "\n" + "\n".join(found))

    def test_list_command_defines_the_plugin_root(self):
        text = (ROOT / "commands/list.md").read_text(encoding="utf-8")
        for needle in ("**`<gốc_plugin>`** là thư mục gốc của plugin", "${CLAUDE_PLUGIN_ROOT}", "Thay bằng đường thật"):
            with self.subTest(needle=needle):
                self.assertIn(needle, text)


class ScannerProofTests(unittest.TestCase):
    """Bộ quét phải đỏ với đúng những dạng lệnh hỏng."""

    def test_bare_path_with_a_flag_is_caught(self):
        found = problems_in("Cổng: `scripts/polish_check.py --before …`.")
        self.assertEqual(len(found), 1)
        for reason in ('thiếu python "<gốc_plugin>/', "thiếu --after"):
            self.assertIn(reason, found[0])

    def test_each_broken_form_is_caught(self):
        script = 'python "<gốc_plugin>/shared/scripts/check_spans.py"'
        cases = {
            "python shared/scripts/editorial.py <bản.md>": "thiếu python",
            "station_resolve.py slot work": "thiếu python",
            'python "<gốc_plugin>/shared/scripts/khong_co.py"': "script không tồn tại",
            f"{script} --meta <ca>/draft.meta.json": "thiếu --text",
            f"{script} --meta --text <ca>/draft.md": "--meta thiếu giá trị",
            f"{script} --meta a --text b --khong-co c": "tham số lạ --khong-co",
            'python "<gốc_plugin>/shared/scripts/editorial.py"': "thiếu tham số source",
            'python "<gốc_plugin>/scripts/station_resolve.py" slot': "thiếu tham số key",
            'python "<gốc_plugin>/studio.py"': "thiếu lệnh con",
            "python -I shared/scripts/editorial.py bai.md": "thiếu python",
            "python3.12 shared/scripts/editorial.py bai.md": "thiếu python",
            "py -3 shared/scripts/editorial.py bai.md": "thiếu python",
            "python '<gốc_plugin>/shared/scripts/editorial.py' bai.md": "thiếu python",
            'python "${CLAUDE_PLUGIN_ROOT}/shared/scripts/editorial.py" bai.md': "thiếu python",
            'python "<gốc_plugin>/scripts/station_resolve.py" slot khongco': "giá trị lạ khongco",
            'python "<gốc_plugin>/shared/scripts/export_docx.py" a.md --delivery sai': "giá trị lạ sai",
            'python "<gốc_plugin>/studio.py" install --host sai': "giá trị lạ sai",
            'python "<gốc_plugin>/shared/scripts/editorial.py" a b': "thừa tham số b",
        }
        for command, reason in cases.items():
            for text in (f"Chạy `{command}`.", f"```bash\n{command}\n```\n"):
                with self.subTest(text=text):
                    self.assertIn(reason, "; ".join(problems_in(text)))

    def test_second_review_calls_beginning_with_positional_arguments(self):
        for call in ("extract.py bai.md --out ca", "extract.py <bai> --weird ca",
                     "evaluate.py <bản ghi>", "evaluate.py ca", "extract.py bai.md"):
            with self.subTest(call=call):
                self.assertIn("thiếu python", " ".join(problems_in(f"`{call}`")))
        self.assertIn("tham số lạ --weird", " ".join(problems_in("`extract.py <bai> --weird ca`")))
        self.assertEqual(problems_in("Xem `extract.py` để tách câu."), [])
        call = 'python "<gốc_plugin>/skills/05-forensics/scripts/extract.py" "bai co khoang trang.md" --out ca'
        self.assertEqual(problems_in(f"`{call}`"), [])

    def test_good_commands_and_plain_mentions_pass(self):
        good = (
            "Đọc `shared/scripts/scoring.py`, chạy `counters.py` sau.\n\n"
            '`python "<gốc_plugin>/scripts/station_resolve.py" slot work --ensure` rồi\n'
            '`python "<gốc_plugin>/studio.py" doctor`.\n\n'
            '```\npython "<gốc_plugin>/shared/scripts/profile_build.py" --writer <slug> \\\n'
            "  --samples-dir <thư mục bài mẫu> --keep-manual\n```\n"
        )
        self.assertEqual(problems_in(good), [])
        self.assertEqual(sum(1 for _ in calls(good)), 3)


if __name__ == "__main__":
    unittest.main()
