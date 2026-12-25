"""Build an isolated R6 source overlay from pinned LazyBonesLZY fixes and Honor UFS nodes."""
from stage import D, digest, run
import re
import shutil
from pathlib import Path

PINNED_COS17 = '9a7d7cac90c46374b7e6e5d94785495ffe3f9a65'

KERNEL_PATCHES = (
    # R2/R3 hardware stability baseline
    'ufs-no-req-polled-poison',
    'hv-haptics-kvcalloc',
    'qcom-ramdump-nonblocking-devcd',
    # R6 upstream / Marble stability & efficiency (zero OPlus services)
    'erofs-nowarn',
    'f2fs-last-readahead-bio-vector',
    'f2fs-plain-casefold-exact-match',
    'mm-validate-compaction-fast-min-target',
    'mm-swap-out-skip-shadow',
    'upstream-cpu-opt',
    'mi-thermal-log',
)

DRIVER_PATCHES = (
    # R2/R3 display, touch & WLAN recovery
    'disp-feature-als-events',
    'goodix-spi-pm-resume-wait',
    # R6 speaker PA firmware spam fix, GPU A725 fixes, display CWB safety
    'aw882xx-cali-once',
    'kgsl-a725-ahb-nowarn',
    'kgsl-scm-nowarn',
    'sde-cwb-safety',
)


def apply_patch(root_dir: Path, base_dir: Path, text: str, *, copy_from_base: bool, label: str):
    paths = sorted(set(re.findall(r'^--- a/([^\t\n]+)', text, re.M)))
    if not paths:
        raise ValueError(f'Patch {label} contained no target files')
    before = {}
    for rel in paths:
        dst = root_dir / rel
        if copy_from_base and not dst.exists():
            dst.parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(base_dir / rel, dst)
        before[rel] = digest(dst)
    clean = re.sub(r'^index 0000000\.\.[^\n]*\n', '', text, flags=re.M)
    run('patch', '-p1', '--batch', '--forward', '--no-backup-if-mismatch', '-F1', '-d', str(root_dir),
        input=clean.encode())
    for rel in paths:
        if digest(root_dir / rel) == before[rel]:
            raise RuntimeError(f'Patch {label} did not modify {rel}!')
    return paths


def main():
    repo = D / 'LazyBonesLZY'
    actual = run('git', '-C', repo, 'rev-parse', 'HEAD', text=True).strip()
    if actual != PINNED_COS17:
        raise ValueError(f'Unexpected LazyBonesLZY HEAD: {actual}')

    base = D / 'work/marble'
    lab = D / 'honor-r6'
    src_overlay = lab / 'overlay/src'
    mod_tree = lab / 'modules'
    if not mod_tree.is_dir():
        raise FileNotFoundError(f'Expected isolated modules copy at {mod_tree}')

    if src_overlay.exists():
        shutil.rmtree(src_overlay)
    src_overlay.mkdir(parents=True, exist_ok=True)
    touched_src = []
    touched_mod = []

    for name in KERNEL_PATCHES:
        patch = repo / 'patches/kernel' / f'marble-{name}.patch'
        touched_src.extend(apply_patch(src_overlay, base / 'src', patch.read_text(),
                                       copy_from_base=True, label=name))

    # Hardened Honor /proc/bootdevice read-only UFS descriptor nodes
    ufs_patch = Path(__file__).with_name('ufs-honor-r6.patch')
    touched_src.extend(apply_patch(src_overlay, base / 'src', ufs_patch.read_text(),
                                   copy_from_base=True, label='ufs-honor-r6'))

    for name in DRIVER_PATCHES:
        patch = repo / 'patches/drivers' / f'marble-{name}.patch'
        text = patch.read_text()
        if name == 'disp-feature-als-events':
            text = text.replace('display->panel->power_mode = SDE_MODE_DPMS_ON;',
                                'display->panel->panel_initialized = true;')
        elif name == 'goodix-spi-pm-resume-wait':
            text = text.split('diff --git a/qcom/opensource/touch-drivers/goodix_berlin_driver/goodix_ts_core.c')[0]
            text += Path(__file__).with_name('goodix-marble.patch').read_text()
        touched_mod.extend(apply_patch(mod_tree, base / 'modules', text,
                                       copy_from_base=False, label=name))

    # R3 CNSS2 recovery hunks only (no custom sysfs / vendor reset API)
    cnss_text = (repo / 'patches/drivers/marble-wlan-cnss2-recovery-fixes.patch').read_text()
    selected = ''
    for name, first, end in [('main.c', '@@ -1563,', '@@ -8202,'),
                             ('pci.c', '@@ -4964,', 'diff --git')]:
        rel = 'qcom/opensource/wlan/platform/cnss2/' + name
        start = cnss_text.index(first, cnss_text.index('--- a/' + rel))
        selected += f'--- a/{rel}\n+++ b/{rel}\n' + cnss_text[start:cnss_text.index(end, start)]
    touched_mod.extend(apply_patch(mod_tree, base / 'modules', selected,
                                   copy_from_base=False, label='cnss2-recovery'))

    # Touch every patched source so Kbuild reliably recompiles all modified units.
    for rel in sorted(set(touched_src)):
        (src_overlay / rel).touch()
    for rel in sorted(set(touched_mod)):
        (mod_tree / rel).touch()

    print(f'R6 overlay ready & verified non-empty diffs: {len(set(touched_src))} kernel files, {len(set(touched_mod))} driver files')
    print(run('python3', '-B', repo / 'verification/test-disp-feature-als-events.py', mod_tree, text=True).strip())
    print(run('python3', '-B', repo / 'verification/test-marble-f2fs-last-read-bio.py',
              base / 'src/fs/f2fs/data.c', src_overlay / 'fs/f2fs/data.c', text=True).strip())
    print(run('python3', '-B', repo / 'verification/test-marble-f2fs-plain-casefold-exact-name.py',
              base / 'src', src_overlay / 'fs/f2fs/dir.c', text=True).strip())
    print(run('python3', '-B', Path(__file__).with_name('test_nodes_r6.py'), text=True).strip())


if __name__ == '__main__':
    main()
