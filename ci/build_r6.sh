#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")/../.r63-evidence/kernel66"
base=$PWD/work/marble
lab=$PWD/honor-r6
test ! -e "$lab/artifacts"
mkdir -p "$lab"

# Isolated copies on ext4; private signing key stays strictly inside work/marble/out/certs.
if [ ! -d "$lab/out" ]; then
    rsync -a --exclude=certs/signing_key.pem --exclude=.marble-signer "$base/out/" "$lab/out/"
fi
if [ ! -d "$lab/modules" ]; then
    rsync -a "$base/modules/" "$lab/modules/"
fi

python3 -B ../../marble-kernel66/port_r6.py

args=(
    --bind "$lab/out" "$base/out"
    --ro-bind "$base/out/certs/signing_key.pem" "$base/out/certs/signing_key.pem"
    --bind "$lab/modules" "$base/modules"
    --bind "$lab" "$lab"
)
while IFS= read -r rel; do
    args+=(--ro-bind "$lab/overlay/src/$rel" "$base/src/$rel")
done < <(cd "$lab/overlay/src" && find . -type f \( -name '*.c' -o -name '*.h' \) | sed 's|^\./||' | sort)

export PATH="$base/llvm/clang-r510928/bin:$PWD/tools/usr/bin:$PWD/env/bin:$PATH"
export PKG_CONFIG_PATH=/usr/lib/openssl-3/pkgconfig
export KCONFIG_CONFIG="$base/out/.config"
export VARIANT=rootless
export KBUILD_BUILD_USER=build KBUILD_BUILD_HOST=marble KBUILD_BUILD_VERSION=3
export KBUILD_BUILD_TIMESTAMP='Thu Nov 19 12:00:00 UTC 2026' SOURCE_DATE_EPOCH=1795089600 LC_ALL=C TZ=UTC

# Verify required rootless config flags without mutating work/marble.
for flag in CONFIG_LTO_CLANG_THIN=y CONFIG_CFI_CLANG=y CONFIG_MI_DCVS_ARBI=y CONFIG_SCHED_WALT=m CONFIG_DM_VERITY=y CONFIG_EROFS_FS=y CONFIG_MODULE_SIG_SHA256=y CONFIG_LRU_GEN_ENABLED=y CONFIG_ZRAM_DEF_COMP_LZ4=y '# CONFIG_KSU is not set'; do
    grep -Fx "$flag" "$lab/out/.config" >/dev/null
done

# 1) Build Image and in-tree modules inside read-only sandbox over base/src.
bwrap --ro-bind / / --dev /dev --tmpfs /tmp "${args[@]}" \
    make -C "$base/src" O="$base/out" ARCH=arm64 LLVM=1 LLVM_IAS=1 LOCALVERSION= -j8 Image modules

# 2) Pre-check Image embedded certificate matches the private key.
bwrap --ro-bind / / --dev /dev --tmpfs /tmp "${args[@]}" \
    env RUNNER_TEMP="$PWD/work" VARIANT=rootless GITHUB_STEP_SUMMARY="$lab/results.txt" \
    python3 -B AMD178B/ci/marble-verify.py --cert-only

# 3) Build all 28 external driver groups against the new Module.symvers.
bwrap --ro-bind / / --dev /dev --tmpfs /tmp "${args[@]}" \
    env RUNNER_TEMP="$PWD/work" VARIANT=rootless \
    python3 -B - <<'PY'
import os, pathlib, runpy
root = pathlib.Path(os.environ['RUNNER_TEMP']) / 'marble'
script = runpy.run_path('AMD178B/ci/marble-build.py')
script['external'](root, ['make', '-C', str(root / 'src'), 'O=' + str(root / 'out'),
                          'ARCH=arm64', 'LLVM=1', 'LLVM_IAS=1', 'LOCALVERSION=', '-j6'])
PY

# 4) Strip, sign all 441 modules with the Image cert key, verify every CMS signature, and collect artifacts.
mkdir -p "$lab/marble"
ln -sfn "$base/modules" "$lab/marble/modules"
ln -sfn "$base/out" "$lab/marble/out"
ln -sfn "$PWD/work/verified-dtbo.img" "$lab/verified-dtbo.img"

bwrap --ro-bind / / --dev /dev --tmpfs /tmp "${args[@]}" \
    env RUNNER_TEMP="$lab" VARIANT=rootless GITHUB_STEP_SUMMARY="$lab/results.txt" \
    python3 -B AMD178B/ci/marble-verify.py

mv "$lab/marble/artifacts" "$lab/artifacts"
rm -rf "$lab/marble/early"

# 5) Check KMI against frozen symbol list and verify SHA256SUMS.
(cd "$lab/artifacts" && sha256sum --strict -c SHA256SUMS)
python3 -B AMD178B/ci/marble_kmi.py "$lab/artifacts" --out "$lab/kmi.json"
echo "R6 kernel & 441 signed modules ready at $lab/artifacts"
