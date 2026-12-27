"""Mọi lệnh trong `skills/` và `commands/` chạy được từ thư mục bất kỳ.

Agent chạy lệnh đúng theo chữ, và khi cài dạng plugin thì nó đứng ở thư mục của người dùng. Một lệnh
được tính là **chỗ gọi** khi có chữ `python` trước đường `*.py`, hoặc đường `*.py` có tham số `--…`
theo sau, hoặc là `station_resolve.py` kèm lệnh con. Chỗ gọi phải:

1. mở bằng `python "<gốc_plugin>/…"`;
2. trỏ tới script có thật trong repo;
3. đủ tham số bắt buộc và không có tham số lạ, so với `add_argument` trong mã (đọc bằng `ast`).

Chỉ nhắc tên script, không kèm tham số, thì không tính. `<gốc_plugin>` được giải nghĩa ở `list.md`.
"""

import ast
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
# `test_commands.py` còn ghim nguyên văn cụm tên này ở dòng nói thứ tự tìm trạm. Chỉ miễn khi chính
# file đó cũng đưa câu lệnh chạy được.
NAMED_ONLY = {
    ("commands/list.md", "scripts/station_resolve.py root"):
        'python "<gốc_plugin>/scripts/station_resolve.py" root',
}

FENCE = re.compile(r"^[ \t]*```[^\n]*\n(.*?)^[ \t]*```", re.DOTALL | re.MULTILINE)
SPAN = re.compile(r"`([^`]+)`")
SCRIPT_REF = re.compile(
    r'(?P<python>\bpython3?\s+(?:-B\s+|-X\s+utf8\s+)*)?(?P<quote>"?)'
    r'(?P<path>(?:<gốc_plugin>)?[\w./\\-]*\w\.py)(?P=quote)'
)


def chunks(text):
    """Từng dòng lệnh trong khối mã, từng đoạn mã trong câu, rồi phần chữ thường còn lại."""
    for block in FENCE.findall(text):
        for line in re.sub(r"\\\n[ \t]*", " ", block).splitlines():
            yield re.sub(r"\s#\s.*$", "", line)
    for paragraph in re.split(r"\n[ \t]*\n", FENCE.sub("\n", text)):
        for span in SPAN.findall(paragraph):
            yield " ".join(span.split())
        yield " ".join(SPAN.sub(" ` ", paragraph).split())


def constant(node):
    return node.value if isinstance(node, ast.Constant) else None


def interface(path):
    """Lệnh con và tham số mà một script khai."""
    subcommands, arguments = [], []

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
                    "required": bool(keywords.get("required"))
                    or (not name.startswith("-") and keywords.get("nargs") not in ("?", "*")),
                })
        for child in ast.iter_child_nodes(node):
            walk(child, loop_values, only)

    walk(ast.parse(path.read_text(encoding="utf-8")), [], None)
    return subcommands, arguments


def argument_problems(script, rest):
    subcommands, arguments = interface(script)
    tokens = re.sub(r"<[^<>]*>", "X", rest.split("`")[0]).split()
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
        name, equals, _ = token.partition("=")
        if name not in flags:
            problems.append(f"tham số lạ {name}")
        elif not flags[name]["switch"] and not equals:
            if tokens and not tokens[0].startswith("--"):
                tokens.pop(0)
            elif not flags[name]["optional"]:
                problems.append(f"{name} thiếu giá trị")
                continue
        given.add(name)
    problems += [f"thiếu {name}" for name, item in flags.items() if item["required"] and name not in given]
    needed = [item["name"] for item in arguments if not item["name"].startswith("-") and item["required"]]
    problems += [f"thiếu tham số {name}" for name in needed[len(positionals):]]
    return problems


def calls(text):
    """(khớp đường script, phần tham số) của từng chỗ gọi."""
    for chunk in chunks(text):
        found = list(SCRIPT_REF.finditer(chunk))
        for index, match in enumerate(found):
            end = found[index + 1].start() if index + 1 < len(found) else len(chunk)
            rest = chunk[match.end():end]
            first = rest.split()[:1]
            subcommand = match["path"].endswith("station_resolve.py") and first and first[0] in ("root", "slot", "init")
            if match["python"] or subcommand or (first and first[0].startswith("--")):
                yield match, rest


def problems_in(text, name="mẫu.md"):
    found = []
    for match, rest in calls(text):
        path = match["path"]
        mention = f"{path} {' '.join(rest.split()[:1])}".strip()
        full = NAMED_ONLY.get((name, mention))
        if full and not match["python"] and full in text:
            continue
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
        }
        for command, reason in cases.items():
            for text in (f"Chạy `{command}`.", f"```bash\n{command}\n```\n"):
                with self.subTest(text=text):
                    self.assertIn(reason, "; ".join(problems_in(text)))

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
