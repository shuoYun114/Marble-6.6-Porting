# Marble 6.6 第六轮 · 容量与 AVB 预算闭合、稳定性与荣耀节点收尾

**仅离线，不能刷入。** 目录 `linux-dsu/r63-kernel66-honor-r6-lab/`（实体位于 `/mnt/e/AI/honor-marble/linux-dsu/r63-kernel66-honor-r6-lab/`）。内核版本字符串仍为 `6.6.165-4k-marble-r1`，新 `Image` SHA-256 为 `2aa66cb71e7f368b309574048ed15a8d579c333b6060a08d6b81fa8848cf5f77`，嵌入证书 SHA-256 为 `1760c245f03511cc4217a9a56cd950cd3f00285e8c25832b8948147f0e25350f`。保留无 Root 基线、R2/R3/R4/R5 实验产物和 Lunaris 5.10.276 回退路径，未操作手机、未改动 DSU 会话文件或构建私钥。

## 一、8.5 GiB 分区容量与完整 AVB 预算闭合

第五轮采用 16 KiB 压缩簇后，在 Lunaris OTA 声明的 8.5 GiB 分区组上限（`9,122,611,200 B`）下仅余 `25,522,176 B`（约 `24.34 MiB`），补齐 SHA-256 哈希树尚缺约 `44.02 MiB`（未计 FEC 和 footer）。

第六轮核验 6.6.165 内核 `fs/erofs/decompressor.c` 与 `erofs_fs.h`（`Z_EROFS_PCLUSTER_MAX_SIZE = 1 MiB`），确认原生 `CONFIG_EROFS_FS_ZIP=y` 直接支持 64 KiB LZ4 大簇（`max_pclusterblks = 16`，对齐 LZ4 64 KiB 滑窗，不改任何内核配置或 KMI）。将 `system`、`system_ext`、`product`、`odm`、`vendor` 无损重压为 `-zlz4hc,12 -C65536`（4096 字节逻辑块），`vendor_dlkm` 保持 4 KiB 簇：

| 分区 | R5 大小 (B) | R6 大小 (B) | 节省 (B) | SHA-256 哈希树 (B) | RS(255,253) FEC (B) | 含完整 AVB 上界 (B) |
|---|---:|---:|---:|---:|---:|---:|
| `system` | 6,735,609,856 | 6,487,568,384 | 248,041,472 | 51,089,408 | 51,691,520 | 6,590,418,944 |
| `system_ext` | 438,517,760 | 424,251,392 | 14,266,368 | 3,350,528 | 3,383,296 | 431,054,848 |
| `product` | 296,378,368 | 281,231,360 | 15,147,008 | 2,224,128 | 2,244,608 | 285,769,728 |
| `odm` | 84,967,424 | 83,292,160 | 1,675,264 | 663,552 | 671,744 | 84,697,088 |
| `vendor` | 1,504,272,384 | 1,435,156,480 | 69,115,904 | 11,309,056 | 11,436,032 | 1,457,971,200 |
| `vendor_dlkm` | 37,343,232 | 37,347,328 | -4,096 | 299,008 | 303,104 | 38,019,072 |
| **合计** | **9,097,089,024** | **8,748,847,104** | **348,241,920** | **68,935,680** | **69,730,304** | **8,887,930,880** |

- **原始分区组余量**：`+373,764,096 B`（**+356.45 MiB**）；8.5 GiB Virtual A/B（`9,126,805,504 B`，A 槽填充、B 槽为空，1 MiB 对齐、三槽六副本元数据）`lpmake` 组装与六分区逐字节回读全部通过，对齐后尾部余量 `373,694,464 B`。
- **扣除 SHA-256 哈希树（65.74 MiB）后余量**：`+304,828,416 B`（**+290.71 MiB**）。
- **扣除完整 AVB（哈希树 65.74 MiB + RS(255,253) FEC 66.50 MiB + 6×68 KiB vbmeta/footer 上界 0.40 MiB = 132.64 MiB）后净余量**：`+234,680,320 B`（**+223.81 MiB**）。RS(255,253) FEC 计算公式已与 Lunaris 原厂 `vbmeta.img`、`vbmeta_system.img` 全部 6 个描述符逐字节比对一致。
- **启动分区预算**：`boot.img`（`55,328,768 / 201,326,592 B`）、`vendor_boot.img`（`13,750,272 / 100,663,296 B`）、`dtbo.img`（`25,165,824 / 25,165,824 B`，自身 RSA2048 验签通过，SoC 591 唯一匹配下标 2 且合并 Ukee DTB 摘要一致）。本轮仍未伪造或改写 Lunaris `vbmeta` 签名。

## 二、内核、驱动与轻载稳定性改动

隔离构建于 `.r63-evidence/kernel66/honor-r6/`，在保留 R2/R3/R5 全部修复的基础上，从锁定提交 `9a7d7cac` 精选 10 项非 OPlus、无额外 KMI 变更的硬件与稳定性修复，全部通过 `patch -p1` 严格哈希变化校验、单元测试及实编产物符号核验：

- **内置内核（`Image` 与树内模块）**：
  - `ufs-honor-r6.patch`：在 R5 四个只读 `/proc/bootdevice/{size,life_time_est_typ_a,life_time_est_typ_b,pre_eol_info}` 节点基础上增加宿主指针归属与重复注册防重入保护；`test_nodes_r6.py` 实编回调与生命周期测试通过。
  - `marble-erofs-nowarn.patch`：消除压缩 EROFS 在内存压力下的 `GFP_NOWAIT` 分配刷屏。
  - `marble-f2fs-last-readahead-bio-vector.patch` 与 `marble-f2fs-plain-casefold-exact-match.patch`：减少 `/data` F2FS 预读末尾 BIO 向量浪费及明文精确文件名查表开销（LazyBonesLZY 两组 F2FS 单元测试全绿）。
  - `marble-mm-validate-compaction-fast-min-target.patch` 与 `marble-mm-swap-out-skip-shadow.patch`：修补快速内存规整目标校验并跳过 zRAM 换出时无用的 xarray 查询。
  - `marble-upstream-cpu-opt.patch`（`cpufreq_schedutil.c`、`cpufreq_walt.c`）：回移植 Linux 6.12 的 `smp_wmb()`/`smp_mb()` 内存屏障，防止 ARM64 弱序下漏掉温控/FreqQoS 降频上限。
  - `marble-mi-thermal-log.patch`：修正面板指针日志错误打印 `PTR_ERR`。
- **外置驱动（重新编译并全量验签）**：
  - `marble-aw882xx-cali-once.patch`（`aw882xx_dlkm.ko`）：核实 r63 `vendor/firmware` 不含 `aw_cali.bin`（仅含 `aw882xx_acf.bin`），改为缺失后只探测一次，消除每次播放音频唤醒 `ueventd` 刷屏带来的轻载功耗浪费。
  - `marble-kgsl-a725-ahb-nowarn.patch` 与 `marble-kgsl-scm-nowarn.patch`（`msm_kgsl.ko`）：修复 `gen7_iommu_fault_block` 静态缓冲区竞态（改为 `DEFINE_PER_CPU`）、限流故障日志并抑制 Adreno 725（`gen7_4_0`）良性 AHB/SCM 报错。
  - `marble-sde-cwb-safety.patch`（`msm_drm.ko`）：补齐 CWB 卸载拆链保护（`sde_hw_ctl_wb2_detach_retire`、空 `ctl` 判空与失败回滚）。
- **KMI 与签名**：`Module.symvers` 与 R3/R5 逐字节一致，KMI `STATIC_MATCH`（0 变更、0 冲突）；`vendor_dlkm` 全部 441 个与 `vendor_boot` 全部 242 个 `.ko` 模块已用从新 `Image` 提取的嵌入 X.509 证书逐个通过 `openssl cms -verify` 独立验签。

## 三、荣耀节点与进程组核验结论

- **补齐 R5 遗留的 CPU 掩码联动缺口**：
  - 核查发现 `system_ext/etc/init/init.honor.iaware.a53.rc` 在 `on init` 时将 `/dev/cpuset/key-background/cpus` 设为 `0-7`，而 `vendor/etc/init/init.oddo.rc` 在 `sys.boot_completed=1` 阶段仅收窄了 `background`/`low-bg`（`1-3`）和 `system-background`（`1-5`），未同步收窄 `key-background`，导致关键后台进程可能唤醒中大核及 X2 超大核。
  - R6 在 `vendor/etc/init/init.oddo.rc` 的 `sys.boot_completed=1` 补充 `write /dev/cpuset/game/cpus 0-7` 与 `write /dev/cpuset/key-background/cpus 1-3`；并在 `system/etc/init/hw/init.rc` 仿照荣耀 `hwrme.rc`（`vip/cpus`）为 `/dev/cpuset/{game,key-background}/cpus` 增加 `chown root system` 和 `chmod 0664`，便于上层动态调整。
- **明确不暴露 `/proc/bootdevice/wb_enable` 的证据**：
  - `drivers/ufs/host/ufs-qcom.c` 对 SM8475 同时启用 `UFSHCD_CAP_CLK_SCALING` 与 `UFSHCD_CAP_WB_WITH_CLK_SCALING`，内核 `ufs-sysfs.c` 在该模式下明确拒绝手动切换 WriteBooster（返回 `-EOPNOTSUPP`）以防与调频联动冲突；同时 `plat_sepolicy.cil` 未授予 `system_server` 写 `proc_diskstats` 权限。因此保留只读四节点（`services-magic.jar` 与 `libiawared.so` 共同消费）且不开放可写 `wb_enable` 为安全设计。
- **SELinux**：四分区（`system`、`system_ext`、`product`、`vendor`）静态 CIL 核验既有冲突 `129,841`，**新增冲突 0**，零新增 `allow` 规则。

## 四、剩余缺口

- 荣耀私有闭源框架/驱动协议（FAS、RTG、VIP、UPSI、HME、RCC、网络加速及 11 个缺符号且 CRC 不符的原厂 6.6.56 模块）仍未接入。
- `HwLightsService` 的 `/sys/class/leds/lcd_backlight0/max_brightness` 与 `panel0-backlight` 需真机现场核对，保留既有适配库 `libmb_blfix.so`。
- 完整可信启动签名链仍需在选定独立测试宿主和签名方案后执行签名（容量缺口现已彻底闭合）。
- 真机开机、双击唤醒、亮度/相机/NFC/通信、帧耗时、温升与待机功耗均尚未实测。

## 五、离线复验命令

```bash
set -eo pipefail
bash .r63-evidence/kernel66/dsu/run.sh python3 -B marble-kernel66/verify_r6.py
python3 -B marble-kernel66/test_nodes_r6.py
bash .r63-evidence/kernel66/dsu/run.sh python3 -B marble-kernel66/verify.py --r5
python3 -B marble-kernel66/test_nodes.py
```

证据文件：`.r63-evidence/kernel66/r6-build.log`、`.r63-evidence/kernel66/r6-stage.log`、`.r63-evidence/kernel66/r6-verify.log`、`.r63-evidence/kernel66/r6-test-nodes.log`、`.r63-evidence/kernel66/honor-r6/kmi.json`、`.r63-evidence/kernel66/honor-r6/verify-r6-summary.json`。
