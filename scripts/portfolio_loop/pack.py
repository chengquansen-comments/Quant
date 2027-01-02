"""Package the isolated test service. No workspace directories are copied wholesale."""
from pathlib import Path
import json
from hashlib import sha256
import os
import subprocess
import zipfile
from .export_adapter import emit_runtime


def go_list():
    pkgs = subprocess.check_output(
        [
            "go",
            "list",
            "-deps",
            "-f",
            "{{if and .Module .Module.Main}}{{.ImportPath}}{{end}}",
            "./internal/saas/portfoliopaper",
            "./internal/saas/auth",
        ],
        text=True,
    )
    ds = [Path(k.replace("quantsaas/", "")) for k in pkgs.splitlines() if k.startswith("quantsaas/")]
    files = sorted(
        p
        for d in ds
        for p in d.glob("*.go")
        if not p.name.endswith("_test.go") or d.name == "portfoliopaper"
    )
    api = Path("internal/saas/api")
    files += sorted(api.glob("portfolio_*_test.go"))
    files += [
        api / k
        for k in (
            "portfolio_install.go",
            "handler_portfolio_review.go",
            "handler_position_basis.go",
            "handler_position_basis_test.go",
            "middleware.go",
        )
    ]
    files += [
        Path(k)
        for k in (
            "cmd/portfolio-paper/main.go",
            "go.mod",
            "go.sum",
            "runbooks/official-portfolio-review.json",
            "tools/soxs_template/test_z8_portfolio_review_feed.py",
            "tools/soxs_template/z8_portfolio_review_adapter.py",
            "coordination/portfolio-workbench/success-criteria.json",
        )
    ]
    return sorted(set(files))


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "coordination/portfolio-workbench/release"


def pack():
    if Path.cwd() != ROOT or not __debug__:
        raise ValueError("use the project root and keep assertions")
    target = ROOT / "data/local/portfolio-development/paper-release"
    subprocess.run(["node", "scripts/portfolio_loop/browser.mjs", "build", str(target)], check=True)
    source, files = {}, {}

    def put(name, value):
        assert name not in files and ".." not in name and not name.startswith(("/", "data/"))
        assert not name.lower().endswith((".yaml", ".db", ".exe", ".env", ".key", ".pem"))
        files[name] = value.replace(b"\r\n", b"\n")

    for path in go_list():
        put(path.as_posix(), path.read_bytes())
        source[path.as_posix()] = sha256(files[path.as_posix()]).hexdigest()
    emit_runtime(put, ROOT)
    put("web/index.html", (target / "dist/tests/portfolio-loop.html").read_bytes())
    for f in (target / "dist/assets").iterdir():
        assert f.suffix in (".js", ".css")
        put("web/assets/" + f.name, f.read_bytes())
    assert len([k for k in files if k.startswith("web/assets/")]) >= 2
    put(
        "requirements.txt",
        b"numpy==1.26.4 --hash=sha256:cd25bcecc4974d09257ffcd1f098ee778f7834c3ad767fe5db785be9a4aa9cb2\n",
    )
    lock = dict(
        schema="quant-portfolio-paper@1",
        strategy="Z8.MS275E@0.1.0",
        python="3.11",
        go="go1.26.4",
        platform="windows/amd64",
        orders_enabled=False,
        source=source,
        release={k: sha256(v).hexdigest() for k, v in files.items()},
    )
    put("MANIFEST.json", (json.dumps(lock, sort_keys=True, indent=2) + "\n").encode())
    OUT.mkdir(parents=True, exist_ok=True)
    output = OUT / "paper-source.zip"
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for name in sorted(files):
            info = zipfile.ZipInfo(name, (2027, 1, 2, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, files[name], compress_type=zipfile.ZIP_DEFLATED, compresslevel=6)
    checksum = sha256(output.read_bytes()).hexdigest()
    (OUT / "paper-source.sha256").write_bytes((checksum + "  paper-source.zip\n").encode())
    print(len(files), output.stat().st_size, checksum)


if __name__ == "__main__":
    pack()
