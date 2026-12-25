# Marble 6.6 Honor R6

> **⚠️ 未经实机测试 · 不建议直接使用**
>
> 本分支（`honor-r6`）为实验性适配源码归档，目前**仅完成离线编译、签名核验、单元测试与分区回读，未经任何真机开机、功能或功耗测试**，不建议直接用于主力机或单独刷入。
>
> 需配合 [`shuoYun114/Marble-honor`](https://github.com/shuoYun114/Marble-honor) 仓库使用。本项目暂不再继续迭代，代码与补丁按当前状态开源归档。

Redmi Note 12 Turbo（`marble`，SM7475）MagicOS 11 适配用的 **Linux 6.6.165-4k-marble-r1** 内核补丁层。

## 仓库内容

| 路径 | 说明 |
| --- | --- |
| [`patches/honor-r6/kernel/`](patches/honor-r6/kernel/) | R2/R3/R6 内核补丁，含荣耀只读 `/proc/bootdevice` 存储节点（`ufs-honor-r6.patch`）及稳定性/效率修复 |
| [`patches/honor-r6/drivers/`](patches/honor-r6/drivers/) | 驱动补丁：显示 ALS 事件、Goodix SPI resume 等待、CNSS2 恢复、AW882xx 校准日志去重、KGSL A725/SCM、SDE CWB 安全保护 |
| [`verification/honor-r6/test_nodes_r6.py`](verification/honor-r6/test_nodes_r6.py) | 荣耀 UFS 只读节点的离线单元测试 |
| [`ci/port_r6.py`](ci/port_r6.py) · [`ci/build_r6.sh`](ci/build_r6.sh) | R6 补丁应用与离线构建脚本 |
| [`docs/HONOR-R6.zh.md`](docs/HONOR-R6.zh.md) | R6 完整变更、校验结果与已知缺口记录 |

本仓库仅包含源码补丁、脚本与文档，**不包含私钥与编译二进制产物**。

## 变更记录（Changelog）

### R6（当前归档版本）

- **荣耀节点**：新增只读 `/proc/bootdevice/{size,life_time_est_typ_a,life_time_est_typ_b,pre_eol_info}`，接入真实 UFS 读数，并补齐归属校验、空指针/重复注册保护与部分创建失败回滚。
- **稳定性与驱动修复**：合入 UFS、haptics、ramdump、EROFS、F2FS、MM、CPU 内存屏障、thermal log、AW882xx、KGSL A725/SCM、SDE CWB 安全保护、ALS 事件、Goodix resume 等待及 CNSS2 恢复 hunk（不含私有 sysfs/重置 API）。
- **离线验证**：441 个模块签名核验、KMI 静态检查、节点单元测试与分区回读通过；SELinux 新增冲突为 0。

### 已知缺口

- 未经过真机开机、流畅度、外设与功耗实测。
- 荣耀私有接口（如 FAS / RTG / VIP / HME / HyperHold 等）未完整移植；`/proc/bootdevice/wb_enable` 因平台限制保持未暴露。

## 开源与致谢

- 上游基线：[`AMD178B/Marble-6.6-Porting`](https://github.com/AMD178B/Marble-6.6-Porting)（`main` 分支 `6f8cff6` 保持原样未动）
- 补丁参考：[`LazyBonesLZY`](https://github.com/LazyBonesLZY)（R2/R3/R6 部分内核与驱动稳定性补丁）
- 配套系统仓库：[`shuoYun114/Marble-honor`](https://github.com/shuoYun114/Marble-honor)
- 许可信息见 [`LICENSES/`](LICENSES/) 与 [`NOTICE.md`](NOTICE.md)
