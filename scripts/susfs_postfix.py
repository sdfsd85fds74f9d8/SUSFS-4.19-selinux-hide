import io

def rd(p): return io.open(p, encoding="utf-8").read()
def wr(p, s): io.open(p, "w", encoding="utf-8").write(s)

# ---- fs/proc/fd.c : include + externs
p = "fs/proc/fd.c"; s = rd(p); ch = False
if "susfs_def.h" not in s:
    s = s.replace("#include <linux/proc_fs.h>", "#include <linux/proc_fs.h>\n#ifdef CONFIG_KSU_SUSFS\n#include <linux/susfs_def.h>\n#endif", 1); ch = True
if "susfs_get_non_sus_mnt_id_from_mnt" not in s.split("static int seq_show")[0]:
    ext = ("#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\n"
           "extern int susfs_get_non_sus_mnt_id_from_mnt(struct mount *orig_mnt);\n"
           "#endif\n"
           "#ifdef CONFIG_KSU_SUSFS_SUS_KSTAT\n"
           "extern bool susfs_is_inode_sus_kstat(struct inode *inode, bool *out_is_fuse);\n"
           "extern void susfs_sus_kstat_spoof_proc_fd_seq_show(int *out_target_mnt_id, unsigned long *out_target_ino, dev_t target_dev);\n"
           "#endif\n\n")
    s = s.replace("static int seq_show", ext + "static int seq_show", 1); ch = True
if ch: wr(p, s); print(" fd.c fixed")

# ---- fs/super.c
p = "fs/super.c"; s = rd(p); ch = False
if "susfs_def.h" not in s:
    s = s.replace("#include <linux/user_namespace.h>", "#include <linux/user_namespace.h>\n#ifdef CONFIG_KSU_SUSFS\n#include <linux/susfs_def.h>\n#endif", 1); ch = True
if "extern bool susfs_is_current_ksu_domain" not in s:
    s = s.replace('#include "internal.h"', '#include "internal.h"\n\n#ifdef CONFIG_KSU_SUSFS_SUS_MOUNT\nextern bool susfs_is_current_ksu_domain(void);\nextern struct static_key_true susfs_is_sdcard_android_data_not_decrypted;\n#endif\n', 1); ch = True
if ch: wr(p, s); print(" super.c fixed")

# ---- fs/proc/task_mmu.c : show_map_vma
p = "fs/proc/task_mmu.c"; s = rd(p)
old = ("\tif (file) {\n"
       "\t\tstruct inode *inode = file_inode(vma->vm_file);\n"
       "\t\tdev = inode->i_sb->s_dev;\n"
       "\t\tino = inode->i_ino;\n"
       "\t\tpgoff = ((loff_t)vma->vm_pgoff) << PAGE_SHIFT;\n"
       "\t}")
if old in s:
    new = ("\tif (file) {\n"
           "\t\tstruct inode *inode = file_inode(vma->vm_file);\n"
           "#ifdef CONFIG_KSU_SUSFS_OPEN_REDIRECT\n"
           "\t\tif (SUSFS_IS_INODE_OPEN_REDIRECT(inode)) {\n"
           "\t\t\tchar *spoofed_redirected_name = NULL;\n"
           "\t\t\tint srcu_idx = srcu_read_lock(&susfs_srcu_open_redirect);\n"
           "\t\t\tint ret = susfs_open_redirect_spoof_show_map_vma_srcu(inode, &ino, &dev, &spoofed_redirected_name);\n"
           "\t\t\tif (!ret) {\n"
           "\t\t\t\tpgoff = ((loff_t)vma->vm_pgoff) << PAGE_SHIFT;\n"
           "\t\t\t\tstart = vma->vm_start;\n"
           "\t\t\t\tend = vma->vm_end;\n"
           "\t\t\t\tshow_vma_header_prefix(m, start, end, flags, pgoff, dev, ino);\n"
           "\t\t\t\tseq_pad(m, ' ');\n"
           "\t\t\t\tif (spoofed_redirected_name)\n"
           "\t\t\t\t\tseq_puts(m, spoofed_redirected_name);\n"
           "\t\t\t\tseq_putc(m, '\\n');\n"
           "\t\t\t\tsrcu_read_unlock(&susfs_srcu_open_redirect, srcu_idx);\n"
           "\t\t\t\treturn;\n"
           "\t\t\t}\n"
           "\t\t\tsrcu_read_unlock(&susfs_srcu_open_redirect, srcu_idx);\n"
           "\t\t}\n"
           "#endif\n"
           "#ifdef CONFIG_KSU_SUSFS_SUS_MAP\n"
           "\t\tif (SUSFS_IS_INODE_SUS_MAP(inode))\n"
           "\t\t\treturn;\n"
           "#endif\n"
           "\t\tdev = inode->i_sb->s_dev;\n"
           "\t\tino = inode->i_ino;\n"
           "\t\tpgoff = ((loff_t)vma->vm_pgoff) << PAGE_SHIFT;\n"
           "#ifdef CONFIG_KSU_SUSFS_SUS_KSTAT\n"
           "\t\tsusfs_sus_kstat_spoof_show_map_vma(inode, &dev, &ino);\n"
           "#endif\n"
           "\t}")
    s = s.replace(old, new, 1); wr(p, s); print(" task_mmu fixed")
else:
    print(" !! task_mmu anchor missing")

# ---- fs/namei.c : __lookup_hash
p = "fs/namei.c"; s = rd(p)
if True:
    i = s.find("static struct dentry *__lookup_hash")
    b = s.find("{", i)
    depth = 0; j = b
    while j < len(s):
        if s[j] == "{": depth += 1
        elif s[j] == "}":
            depth -= 1
            if depth == 0: break
        j += 1
    body = s[i:j+1]
    def rep(body, o, n):
        assert o in body, "namei anchor missing: " + o[:60]
        return body.replace(o, n, 1)
    body = rep(body, "\tstruct inode *dir = base->d_inode;\n",
        "\tstruct inode *dir = base->d_inode;\n#ifdef CONFIG_KSU_SUSFS_SUS_PATH\n\tbool found_sus_path = false;\n#endif\n")
    body = rep(body, "\n\tif (dentry)\n\t\treturn dentry;\n",
        "\n#ifdef CONFIG_KSU_SUSFS_SUS_PATH\n\tif (dentry) {\n\t\treturn dentry;\n\t}\n#else\n\tif (dentry)\n\t\treturn dentry;\n#endif\n")
    body = rep(body, "\tdentry = d_alloc(base, name);\n",
        "\tdentry = d_alloc(base, name);\n#ifdef CONFIG_KSU_SUSFS_SUS_PATH\nretry:\n#endif\n")
    tail_anchor = "\tif (unlikely(old)) {\n\t\tdput(dentry);\n\t\tdentry = old;\n\t}\n\treturn dentry;\n"
    tail_new = ("\tif (unlikely(old)) {\n\t\tdput(dentry);\n\t\tdentry = old;\n\t}\n"
        "#ifdef CONFIG_KSU_SUSFS_SUS_PATH\n"
        "\tif (unlikely(dentry) && !IS_ERR(dentry) && dentry->d_inode && !found_sus_path && susfs_is_inode_sus_path(dentry->d_inode)) {\n"
        "\t\tbool is_fuse = dentry->d_inode->i_sb->s_magic == FUSE_SUPER_MAGIC;\n\n"
        "\t\tif (d_in_lookup(dentry))\n\t\t\td_lookup_done(dentry);\n"
        "\t\tif (!(flags & LOOKUP_RCU))\n\t\t\tdput(dentry);\n"
        "\t\tif (is_fuse && (flags & (LOOKUP_CREATE | LOOKUP_EXCL)))\n\t\t\treturn ERR_PTR(-EACCES);\n"
        "\t\tdentry = d_alloc(base, &susfs_fake_qstr_name);\n"
        "\t\tfound_sus_path = true;\n\t\tgoto retry;\n\t}\n"
        "#endif\n\treturn dentry;\n")
    body = rep(body, tail_anchor, tail_new)
    s = s[:i] + body + s[j+1:]
    wr(p, s); print(" namei fixed")

print("POSTFIX DONE")

# ---- fs/stat.c : include susfs_def.h + mount.h
p = "fs/stat.c"; s = rd(p)
if "susfs_def.h" not in s:
    a = "#include <linux/compat.h>"
    assert a in s, "stat.c anchor missing"
    s = s.replace(a, a + "\n#ifdef CONFIG_KSU_SUSFS\n#include <linux/susfs_def.h>\n#include \"mount.h\"\n#endif", 1)
    wr(p, s); print(" stat.c include added")
print("POSTFIX2 DONE")

# ---- mm/maccess.c : strncpy_from_user_nofault (4.19.191 没有)
p = "mm/maccess.c"; s = rd(p)
if "strncpy_from_user_nofault" not in s:
    s = s.rstrip("\n") + '''
long strncpy_from_user_nofault(char *dst, const void __user *unsafe_addr,
			      long count)
{
	mm_segment_t old_fs = get_fs();
	long ret;

	if (unlikely(count <= 0))
		return 0;

	set_fs(USER_DS);
	pagefault_disable();
	ret = strncpy_from_user(dst, unsafe_addr, count);
	pagefault_enable();
	set_fs(old_fs);

	if (ret >= count) {
		ret = count;
		dst[ret - 1] = '\\0';
	} else if (ret > 0) {
		ret++;
	}

	return ret;
}
'''
    wr(p, s); print(" maccess nofault added")

# ---- include/linux/uaccess.h 声明
p = "include/linux/uaccess.h"; s = rd(p)
if "strncpy_from_user_nofault" not in s:
    a = "extern long strnlen_unsafe_user(const void __user *unsafe_addr, long count);"
    assert a in s, "uaccess anchor missing"
    s = s.replace(a, a + "\nextern long strncpy_from_user_nofault(char *dst, const void __user *unsafe_addr, long count);", 1)
    wr(p, s); print(" uaccess.h decl added")

# ---- fs/namespace.c : include + 两个 susfs_get 函数
p = "fs/namespace.c"; s = rd(p)
if "susfs_get_non_sus_mnt_id_from_mnt" not in s:
    if "susfs_def.h" not in s:
        a = "#include <linux/sched/task.h>"
        assert a in s, "ns include anchor missing"
        s = s.replace(a, a + "\n#ifdef CONFIG_KSU_SUSFS\n#include <linux/susfs_def.h>\n#endif", 1)
    s = s.rstrip("\n") + '''
#ifdef CONFIG_KSU_SUSFS
int susfs_get_non_sus_mnt_id_from_mnt(struct mount *orig_mnt) {
	struct mount *mnt = orig_mnt;
	int mnt_id;

	if (mnt->mnt_id < DEFAULT_KSU_MNT_ID)
		return mnt->mnt_id;

	lock_mount_hash();
	for (; mnt && mnt->mnt_parent && mnt != mnt->mnt_parent && mnt->mnt_id >= DEFAULT_KSU_MNT_ID; mnt = mnt->mnt_parent) { }
	mnt_id = mnt->mnt_id;
	unlock_mount_hash();
	return mnt_id;
}

struct vfsmount *susfs_get_non_sus_vfsmnt_from_vfsmnt(struct vfsmount *vfsmnt) {
	struct mount *mnt = real_mount(vfsmnt);

	if (mnt->mnt_id < DEFAULT_KSU_MNT_ID) {
		mntget(&mnt->mnt);
		dget(mnt->mnt.mnt_root);
		return &mnt->mnt;
	}

	lock_mount_hash();
	for (; mnt && mnt->mnt_parent && mnt != mnt->mnt_parent && mnt->mnt_id >= DEFAULT_KSU_MNT_ID; mnt = mnt->mnt_parent) { }
	mntget(&mnt->mnt);
	if (!mnt->mnt.mnt_root || IS_ERR(mnt->mnt.mnt_root)) {
		mntput(&mnt->mnt);
		unlock_mount_hash();
		return vfsmnt;
	}
	dget(mnt->mnt.mnt_root);
	unlock_mount_hash();
	return &mnt->mnt;
}
#endif
'''
    wr(p, s); print(" namespace susfs funcs added")

# ---- ksu_install_fd: 去掉 O_CLOEXEC（否则 exec 后 fd 被关，管理器检测不到内核）
p = "drivers/kernelsu/supercall/supercall.c"; s = rd(p)
if "ksu_install_fd_with_permissions(O_CLOEXEC, 0)" in s:
    s = s.replace("ksu_install_fd_with_permissions(O_CLOEXEC, 0)", "ksu_install_fd_with_permissions(0, 0) /* MSG123 */")
    wr(p, s); print(" ksu_install_fd O_CLOEXEC removed")

# ---- kernel/sys.c : 补 ksu_handle_setresuid 钩子（照 avicii：在 SYSCALL_DEFINE3(setresuid) 里、__sys_setresuid 之前）
p = "kernel/sys.c"; s = rd(p)
if "ksu_handle_setresuid" not in s:
    wrap_old = "SYSCALL_DEFINE3(setresuid, uid_t, ruid, uid_t, euid, uid_t, suid)\n{\n\treturn __sys_setresuid(ruid, euid, suid);\n}"
    assert wrap_old in s, "sys.c setresuid wrapper anchor missing"
    wrap_new = ("#ifdef CONFIG_KSU\n"
        "extern int ksu_handle_setresuid(uid_t ruid, uid_t euid, uid_t suid);\n"
        "#endif\n\n"
        "SYSCALL_DEFINE3(setresuid, uid_t, ruid, uid_t, euid, uid_t, suid)\n"
        "{\n"
        "#ifdef CONFIG_KSU_SUSFS\n"
        "\tif (ksu_handle_setresuid(ruid, euid, suid)) {\n"
        "\t\tpr_info(\"Something wrong with ksu_handle_setresuid()\\n\");\n"
        "\t}\n"
        "#endif\n\n"
        "\treturn __sys_setresuid(ruid, euid, suid);\n"
        "}")
    s = s.replace(wrap_old, wrap_new, 1)
    wr(p, s); print(" kernel/sys.c setresuid hook added")

# ---- 4.19 minimal selinux_hide (DirtySepolicy对策)
p = "security/selinux/selinuxfs.c"; s = rd(p)
if "ksu_selhide_active" not in s:
    a = '#include "conditional.h"'
    assert a in s, "selinuxfs conditional.h anchor missing"
    helper = a + """

#ifdef CONFIG_KSU
#include <linux/cred.h>
#include <linux/sched.h>
#include <linux/mm.h>
static inline bool ksu_selhide_active(void)
{
	return current_uid().val >= 10000 && test_thread_flag(TIF_SECCOMP);
}
static inline bool ksu_selhide_has_ksu(const char *s, size_t len)
{
	static const char * const keys[] = { "ksu", "xposed", "lsposed", "dex2oat_exec", "adb_data_file", "zygisk" };
	int k;
	if (!s)
		return false;
	for (k = 0; k < 6; k++) {
		size_t kl = strlen(keys[k]);
		size_t i;
		for (i = 0; i + kl <= len; i++) {
			if (!memcmp(s + i, keys[k], kl))
				return true;
		}
	}
	return false;
}
#endif
"""
    s = s.replace(a, helper, 1)

    old_tw = '''	data = simple_transaction_get(file, buf, size);
	if (IS_ERR(data))
		return PTR_ERR(data);

	rv = write_op[ino](file, data, size);
	if (rv > 0) {
		simple_transaction_set(file, rv);
		rv = size;
	}
	return rv;'''
    new_tw = '''	data = simple_transaction_get(file, buf, size);
	if (IS_ERR(data))
		return PTR_ERR(data);

#ifdef CONFIG_KSU
	if ((ino == SEL_CONTEXT || ino == SEL_ACCESS) && ksu_selhide_active() &&
	    ksu_selhide_has_ksu(data, size))
		return -EINVAL;
#endif

	rv = write_op[ino](file, data, size);
	if (rv > 0) {
#ifdef CONFIG_KSU
		if (ino == SEL_ACCESS && ksu_selhide_active()) {
			unsigned int a1, a2, a3, a4, a5, a6;
			char ktmp[192];
			size_t l = (size_t)rv < sizeof(ktmp) - 1 ? (size_t)rv : sizeof(ktmp) - 1;
			memcpy(ktmp, data, l);
			ktmp[l] = 0;
			if (sscanf(ktmp, "%x %x %x %x %u %x", &a1, &a2, &a3, &a4, &a5, &a6) == 6)
				rv = scnprintf(data, SIMPLE_TRANSACTION_LIMIT, "%x %x %x %x %u %x", a1, a2, a3, a4, 1, a6);
		}
#endif
		simple_transaction_set(file, rv);
		rv = size;
	}
	return rv;'''
    assert old_tw in s, "transaction_write anchor missing"
    s = s.replace(old_tw, new_tw, 1)

    old_st = '''	filp->private_data = status;

	return 0;
}'''
    new_st = '''	filp->private_data = status;

#ifdef CONFIG_KSU
	if (ksu_selhide_active()) {
		static struct page *ksu_fake_status;
		if (!ksu_fake_status) {
			struct page *np = alloc_page(GFP_KERNEL | __GFP_ZERO);
			if (np) {
				struct selinux_kernel_status *st = page_address(np);
				memcpy(st, page_address(status), sizeof(*st));
				st->sequence = 0;
				st->policyload = 0;
				st->enforcing = 1;
				st->deny_unknown = 1;
				ksu_fake_status = np;
			}
		}
		if (ksu_fake_status)
			filp->private_data = ksu_fake_status;
	}
#endif

	return 0;
}'''
    assert old_st in s, "status anchor missing"
    s = s.replace(old_st, new_st, 1)
    wr(p, s); print(" selinuxfs.c selinux_hide added")

p = "security/selinux/hooks.c"; s = rd(p)
if "ksu_selhide_has_ksu_hook" not in s:
    a = '''	char *str = value;

	/*
	 * Basic control over ability to set these attributes at all.
	 */'''
    b = '''	char *str = value;

#ifdef CONFIG_KSU
	/* ksu_selhide_has_ksu_hook */
	if (current_uid().val >= 10000 && test_thread_flag(TIF_SECCOMP) && str && size >= 3) {
		static const char * const sk[] = { "ksu", "xposed", "lsposed", "dex2oat_exec", "adb_data_file", "zygisk" };
		size_t ki; int kk;
		for (kk = 0; kk < 6; kk++) {
			size_t sl = strlen(sk[kk]);
			for (ki = 0; ki + sl <= size; ki++) {
				if (!memcmp(str + ki, sk[kk], sl))
					return -EINVAL;
			}
		}
	}
#endif

	/*
	 * Basic control over ability to set these attributes at all.
	 */'''
    assert a in s, "setprocattr anchor missing"
    s = s.replace(a, b, 1)
    wr(p, s); print(" hooks.c setprocattr ksu filter added")