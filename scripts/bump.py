"""file-only version bumper (defaults to minor bump: X.Y.Z -> X.(Y+1).0, no git mutations)."""

import argparse
import pathlib
import re
import sys

SEMVER_RE = re.compile(r"^([0-9]+)\.([0-9]+)\.([0-9]+)$")
GRADLE_NAME_RE = re.compile(r'(?m)^(\s*versionName\s*=\s*")([0-9]+\.[0-9]+\.[0-9]+)(")')
GRADLE_CODE_RE = re.compile(r"(?m)^(\s*versionCode\s*=\s*)([0-9]+)")


def compute_next_version(current: str, level: str, explicit: str | None) -> str:
    """compute target X.Y.Z version from current version, level (minor default), or explicit."""
    if explicit:
        clean = explicit.lstrip("v")
        if not SEMVER_RE.match(clean):
            raise ValueError(f"invalid version {explicit!r}; expected X.Y.Z")
        return clean
    m = SEMVER_RE.match(current)
    if not m:
        raise ValueError(f"cannot parse current version {current!r}")
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if level == "major":
        return f"{major + 1}.0.0"
    if level == "minor":
        return f"{major}.{minor + 1}.0"
    if level == "patch":
        return f"{major}.{minor}.{patch + 1}"
    raise ValueError(f"unknown level {level!r}; expected patch, minor, or major")


def compute_android_build(
    version: str, old_build: int | None, explicit: int | None
) -> int:
    """derive deterministic Android versionCode with 10,000-wide ABI headroom."""
    if explicit is not None:
        return explicit
    m = SEMVER_RE.match(version)
    if not m:
        raise ValueError(f"cannot parse version {version!r}")
    major, minor, patch = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if major > 20 or minor > 99 or patch > 99:
        raise ValueError(
            f"version {version} exceeds Android versionCode formula range (<= 20.99.99)"
        )
    derived = (major * 10_000 + minor * 100 + patch) * 10_000
    return max(derived, old_build + 10_000) if old_build is not None else derived


def bump_gradle(
    path: pathlib.Path, level: str, explicit: str | None, build: int | None
) -> tuple[str, str, str]:
    """bump Android build.gradle.kts versionName and derive ABI-safe versionCode."""
    text = path.read_text(encoding="utf-8")
    mn = GRADLE_NAME_RE.search(text)
    mc = GRADLE_CODE_RE.search(text)
    if not mn or not mc:
        raise ValueError(f"missing versionName or versionCode in {path}")
    old_name, old_code = mn.group(2), int(mc.group(2))
    new_name = compute_next_version(old_name, level, explicit)
    new_code = compute_android_build(new_name, old_code, build)
    updated = GRADLE_NAME_RE.sub(rf"\g<1>{new_name}\g<3>", text, count=1)
    updated = GRADLE_CODE_RE.sub(rf"\g<1>{new_code}", updated, count=1)
    path.write_text(updated, encoding="utf-8")
    return f"{old_name} ({old_code})", f"{new_name} ({new_code})", new_name


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="bump project version (file-only, no git mutations)."
    )
    parser.add_argument("--root", type=pathlib.Path, default=pathlib.Path.cwd())
    parser.add_argument("--level", choices=("patch", "minor", "major"), default="minor")
    parser.add_argument("--version", default=None, help="explicit target version X.Y.Z")
    parser.add_argument(
        "--build", type=int, default=None, help="explicit Android versionCode"
    )
    args = parser.parse_args(argv)

    gradle = args.root.resolve() / "app/build.gradle.kts"
    if not gradle.is_file():
        print(f"error: {gradle} not found", file=sys.stderr)
        return 1
    old_v, new_v, tag_ver = bump_gradle(gradle, args.level, args.version, args.build)
    print(f"bumped version: {old_v} -> {new_v}")
    print("next steps (after reviewing git diff and running make precommit):")
    print(
        f'  git commit -am "release v{tag_ver}" && git tag v{tag_ver} && git push && git push origin v{tag_ver}'
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
