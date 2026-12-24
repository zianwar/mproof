import subprocess
from pathlib import Path

from mproof.autoscale import determine_auto_scale, extract_swift_type_names


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def test_extract_swift_type_names() -> None:
    code = """
    @MainActor
    public struct HeroCard: View {
        enum Mode { case month }
    }
    final class HelperModel {}
    """
    assert extract_swift_type_names(code) == ["HeroCard", "Mode", "HelperModel"]


def test_determine_auto_scale_quick_and_full_fanout(tmp_path: Path) -> None:
    _git(tmp_path, "init")
    _git(tmp_path, "config", "user.email", "test@example.com")
    _git(tmp_path, "config", "user.name", "Test")

    (tmp_path / "LeafView.swift").write_text("struct LeafView {}\n", encoding="utf-8")
    (tmp_path / "SharedTheme.swift").write_text("struct SharedTheme {}\n", encoding="utf-8")
    for i in range(4):
        (tmp_path / f"Screen{i}.swift").write_text(
            f"struct Screen{i} {{ let t = SharedTheme() }}\n", encoding="utf-8"
        )
    _git(tmp_path, "add", ".")
    _git(tmp_path, "commit", "-m", "init")

    # Small leaf edit -> quick
    (tmp_path / "LeafView.swift").write_text("struct LeafView { let x = 1 }\n", encoding="utf-8")
    scale, reason = determine_auto_scale(tmp_path, shot_count=1)
    assert scale == "quick"
    assert "Leaf" not in reason or "UI file" in reason

    # Shared type edit -> full via fanout
    (tmp_path / "LeafView.swift").write_text("struct LeafView {}\n", encoding="utf-8")
    (tmp_path / "SharedTheme.swift").write_text("struct SharedTheme { let a = 1 }\n", encoding="utf-8")
    scale2, reason2 = determine_auto_scale(tmp_path, shot_count=1)
    assert scale2 == "full"
    assert "SharedTheme" in reason2

    # Staged large edit (>40 lines) -> standard
    (tmp_path / "SharedTheme.swift").write_text("struct SharedTheme {}\n", encoding="utf-8")
    lines = "\n".join(f"    let v{i} = {i}" for i in range(45))
    (tmp_path / "LeafView.swift").write_text(f"struct LeafView {{\n{lines}\n}}\n", encoding="utf-8")
    _git(tmp_path, "add", "LeafView.swift")
    scale3, reason3 = determine_auto_scale(tmp_path, shot_count=1)
    assert scale3 == "standard"
    assert "lines changed" in reason3
