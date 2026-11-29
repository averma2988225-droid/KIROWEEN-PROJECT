import ast
from hypothesis import given, settings, strategies as st
from lazarus.codemods import modernize_source


def fix(src):
    return modernize_source(src)[0]


def test_numpy_aliases():
    src = "import numpy as np\nx = np.float(1)\ny = np.int(2)\nz = np.float_(3)\nw = np.product([1])\n"
    out = fix(src)
    assert "np.float(" not in out and "float(1)" in out and "np.float64(3)" in out and "np.prod(" in out


def test_numpy_float64_untouched():
    src = "import numpy as np\nx = np.float64(1)\n"
    assert fix(src) == src


def test_requires_numpy_import():
    src = "x = np.float(1)\n"
    assert fix(src) == src


def test_strings_and_comments_untouched():
    src = 'import numpy as np\ns = "np.float is gone"  # np.int too\n'
    assert fix(src) == src


def test_collections_abc_attr_and_import():
    out = fix("import collections\nisinstance(x, collections.Mapping)\n")
    assert "collections.abc.Mapping" in out and "import collections.abc" in out
    ast.parse(out)


def test_collections_from_import_split():
    out = fix("from collections import Mapping, OrderedDict\n")
    assert "from collections.abc import Mapping" in out and "from collections import OrderedDict" in out
    ast.parse(out)


def test_unittest_alias_and_stdlib():
    out = fix("import time\nclass T:\n    def t(self):\n        self.assertEquals(1, 1)\n        time.clock()\n")
    assert "assertEqual(" in out and "perf_counter" in out


def test_removed_module_is_advice_not_edit():
    new, ch, adv = modernize_source("import distutils\n")
    assert new == "import distutils\n" and not ch and adv and adv[0].rule_id == "LZ-REMOVED-MODULE"


def test_syntax_error_skipped():
    new, ch, adv = modernize_source("def (:\n")
    assert new == "def (:\n" and adv[0].rule_id == "LZ-SYNTAX"


# ---- property-based tests ----
LINES = st.sampled_from([
    "x = np.float(1)", "y = np.int(2)", "z = np.product([1, 2])", "w = np.float_(3)", "q = np.float64(4)",
    "isinstance(v, collections.Mapping)", "isinstance(v, collections.abc.Mapping)", "t = time.clock()",
    "s = 'np.float and collections.Mapping'", "# np.int in a comment", "pass", "u = np.array([1])",
])
IDENT = st.from_regex(r"[a-z][a-z0-9_]{0,8}", fullmatch=True).filter(lambda s: s not in {"if", "in", "is", "or", "as", "def", "for", "not", "and", "del", "try", "pass", "from", "import", "class", "with", "else", "elif", "None", "True", "False"})


@st.composite
def modules(draw):
    body = draw(st.lists(st.tuples(IDENT, LINES), min_size=1, max_size=12))
    header = "import numpy as np\nimport collections\nimport time\n"
    return header + "\n".join(f"{ln}  " if False else ln for _, ln in body) + "\n"


@settings(max_examples=60, deadline=None)
@given(modules())
def test_idempotent(src):
    once = fix(src)
    assert fix(once) == once


@settings(max_examples=60, deadline=None)
@given(modules())
def test_output_always_parses(src):
    ast.parse(fix(src))


@settings(max_examples=60, deadline=None)
@given(modules())
def test_string_literals_never_modified(src):
    out = fix(src)
    assert ("'np.float and collections.Mapping'" in src) == ("'np.float and collections.Mapping'" in out)
