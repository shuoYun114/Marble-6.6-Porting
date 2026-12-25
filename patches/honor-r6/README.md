# Marble 6.6 Honor R6 补丁层

> **⚠️ 未经实机测试 · 不建议直接使用**
>
> 本补丁层目前仅完成离线编译、签名核验、单元测试与分区回读，**未经任何真机实测**，不建议直接用于日常使用或单独刷入。本分支需配合 [`shuoYun114/Marble-honor`](https://github.com/shuoYun114/Marble-honor) 仓库一起使用。

基于上游 [`AMD178B/Marble-6.6-Porting`](https://github.com/AMD178B/Marble-6.6-Porting) 的 `main` 分支（提交 `6f8cff6`）整理，仅包含源码补丁、验证脚本与文档，不含私钥与编译二进制产物。

## 内容

- `kernel/ufs-honor-r6.patch`：为荣耀存储管理提供只读 `/proc/bootdevice/{size,life_time_est_typ_a,life_time_est_typ_b,pre_eol_info}` 节点（含 `honor_ufs_dev` 归属校验、空指针/重复注册保护与部分创建失败回滚）。
- `kernel/marble-*.patch`：R2/R3/R6 稳定性与效率修复（UFS、haptics、ramdump、EROFS、F2FS、MM、CPU barrier、thermal log）。
- `drivers/marble-*.patch`：显示 ALS 事件（适配 AMD178B 面板结构）、Goodix SPI resume 等待（含 marble 定制 hunk）、CNSS2 恢复 hunk（不含私有 sysfs/重置 API）、AW882xx 校准日志去重、KGSL A725/SCM、SDE CWB 安全保护。
- `../../verification/honor-r6/test_nodes_r6.py`：荣耀 UFS 只读节点的离线单元测试。
- `../../docs/HONOR-R6.zh.md`：R6 完整离线验证与说明文档。
