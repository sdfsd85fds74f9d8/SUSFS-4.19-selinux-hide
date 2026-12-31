# SUSFS-4.19-selinux-hide
> 已验证：GitHub Actions 可独立构建通过（run [52950093575](https://github.com/sdfsd85fds74f9d8/SUSFS-4.19-selinux-hide/actions/runs/52950093575)，2026-12-31）

OPPO A57 5G (PFTM20 / MT6833 / Android 14 / 4.19.191, non-GKI) 自编译内核：

- **SukiSU Nova** builtin v3.0.0
- **SUSFS v2.4.0**（avicii 4.19 补丁移植）
- **4.19 最小 selinux_hide**（本项目新增：官方 selinux_hide 只在 ≥5.10 编译，4.19 老内核没有现成实现）

实测 Hunter 6.72：检测 111~113 项，**高风险 0**（重启后稳定）。

## 仓库里有什么

| 路径 | 内容 |
|---|---|
| `.github/workflows/build-pftm20.yml` | GitHub Actions 编译流程 + 全部补丁脚本 |
| `scripts/susfs_postfix.py` | 4.19 手工适配脚本（含 selinux_hide 等） |
| `config/kernel.config` | 内核配置 |
| `LICENSE` | GPL-2.0 |

不含 keybox（那是第三方的东西），不包含 boot 二进制（自己编 / 自己从构建产物拿）。

## 4.19 适配改了什么

### 1. 补丁/SUSFS 移植坑
- `kernel/sys.c`：`SYSCALL_DEFINE3(setresuid)` 入口（`__sys_setresuid` 之前）调 `ksu_handle_setresuid`（SUSFS 分支管理器识别必需；放在 commit_creds 之后无效）
- `drivers/kernelsu/supercall/supercall.c`：`ksu_install_fd_with_permissions(0, 0)` 去掉 `O_CLOEXEC`（issue #799）
- `sucompat.c/h`：SUSFS 分支的 `ksu_handle_faccessat` / `ksu_handle_stat` 原型改为 `const char __user **filename_user`
- `rules.c`：`<5.10` 分支的 `susfs_set_batch_sid()`（#1048 已含）
- 其他：`fs/stat.c` 加 `susfs_def.h` + `mount.h`、`fs/super.c` extern 条件、fdinfo helper、`mm/maccess.c` 的 `strncpy_from_user_nofault`、`fs/namespace.c` 补 `susfs_get_non_sus_mnt_id_from_mnt` / `susfs_get_non_sus_vfsmnt_from_vfsmnt`、proc/fd include 等

### 2. 4.19 最小 selinux_hide（本项目核心）
只对「uid>=10000 且带 SECCOMP」的 app 进程生效（`ksu_selhide_active()`）；
词表 `{ksu, xposed, lsposed, dex2oat_exec, adb_data_file, zygisk}`（`ksu_selhide_has_ksu()`）。

- `security/selinux/selinuxfs.c`
  - `selinux_transaction_write`：`SEL_CONTEXT` / `SEL_ACCESS` 命中词表 → 返回 `-EINVAL`
  - `SEL_ACCESS` 成功的返回里把 `avdSeqNo` 改成 1
  - `sel_open_handle_status`：app 进程给假 status page（`sequence=0, policyload=0, enforcing=1, deny_unknown=1`）
- `security/selinux/hooks.c`
  - `selinux_setprocattr`：app 写含词表的 context → `-EINVAL`

效果：DirtySepolicy 之类 oracle 的 `contextEvidence=[] accessEvidence=[] decision=CLEAN` / 或 `INCONCLUSIVE`，不再报 `XPOSED_POLICY` / `ZYGISK_NEXT_POLICY` / `KernelSU policy detected`。
（注：因为返回 EINVAL，oracle 一般是 INCONCLUSIVE 而不是 CLEAN；要 CLEAN 需要官方那套 backup policydb 方案，4.19 上要改结构，本项目未做。）

## 配套设置（Hunter 6.72 高风险 0 的完整配方）

1. **Tricky Store**：`/data/adb/tricky_store/target.txt` 里写 **`com.zhenxi.hunter!`**（带 `!` = 强制 generate 模式，否则 applicationId 会变成 `UnknownPackage`）。
2. **禁用 ColorOS 自动填充无障碍**：`adb shell su -c "pm disable-user --user 0 com.coloros.codebook"`
3. 关开发者选项 / USB 调试 / 无障碍：
   ```
   settings put secure accessibility_enabled 0
   settings delete secure enabled_accessibility_services
   settings put global development_settings_enabled 0
   settings put global adb_enabled 0
   ```
4. SUSFS：`/system/bin/su` 加 sus_path（实测对 Hunter 的 Check Find Root File 中性项无效，见下）。
5. keybox：自备（放 `/data/adb/tricky_store/keybox.xml`）。

## 已知残留（中性项，不算风险）
- `SELinux Policy Check Inconclusive` ×2 —— 我们的 EINVAL 让它拿不到结论
- `Check Root For SideChan` —— 侧信道中性信号（APatch/KP mid-latency，假阳性）
- `Check Find Root File` ×2 —— 仍能看到 `/system/bin/su`（sus_path / open_redirect 对它没生效）

## 构建
把本仓库 push 到 GitHub（main），在 Actions 里手动跑 `build-pftm20` workflow（或它自带触发），产物在 Actions artifacts 里：
`kernel_Image.raw` / `kernel_Image.gz` / `kernel.config` / AnyKernel3 zip。

## 许可
GPL-2.0（内核补丁基于 KernelSU / SukiSU / SUSFS 的 GPL 代码）
