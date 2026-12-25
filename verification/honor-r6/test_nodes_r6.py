"""Compile the actual R6 proc callback and add/remove guard with a deterministic UFS mock."""
from stage import D, run
from pathlib import Path
from tempfile import TemporaryDirectory
import re

source = (D / 'honor-r6/overlay/src/drivers/ufs/core/ufs-sysfs.c').read_text()
header = (D / 'work/marble/src/include/ufs/ufs.h').read_text()

show_body = source[
    source.index('static struct proc_dir_entry *honor_bootdevice;'):
    source.index('#define UFS_DESC_PARAM')
]
life_body = source[source.index('void ufs_sysfs_add_nodes(struct device *dev)'):]

constants = ''.join(
    '#define ' + key + ' ' + re.search(r'\b' + key + r'\s*=\s*(0x\w+)', header)[1] + '\n'
    for key in sorted(set(re.findall(r'\b\w+_DESC_PARAM_\w+', show_body)))
)

mock = r'''
#include <assert.h>
#include <errno.h>
#include <stdio.h>
#include <string.h>
typedef unsigned char u8;
struct proc_dir_entry { int id; };
struct ufs_hba { int dummy; };
struct device { int kobj; struct ufs_hba *drvdata; };
struct dentry { struct { const char *name; } d_name; } entry;
struct file { struct { struct dentry *dentry; } f_path; } file = { { &entry } };
struct seq_file { struct file *file; void *private; char buf[64]; } output = { &file };
#define ARRAY_SIZE(x) (sizeof(x) / sizeof(*x))
#define seq_printf(m, ...) snprintf((m)->buf, 64, __VA_ARGS__)
#define QUERY_DESC_IDN_GEOMETRY 1
#define QUERY_DESC_IDN_HEALTH 2
#define GLOBAL_ROOT_UID 0
#define KGIDT_INIT(x) (x)
#define dev_err(dev, ...) ((void)0)
static int ufs_sysfs_groups = 0;
static int mkdir_calls = 0, create_calls = 0, remove_calls = 0, set_user_calls = 0;
static struct proc_dir_entry fake_dir = { 1 }, fake_ent = { 2 };
static int fail_create_at = -1;
static struct ufs_hba *dev_get_drvdata(struct device *d) { return d->drvdata; }
static int sysfs_create_groups(int *k, int g) { (void)k; (void)g; return 0; }
static void sysfs_remove_groups(int *k, int g) { (void)k; (void)g; }
static struct proc_dir_entry *proc_mkdir(const char *n, void *p) {
    (void)p; assert(!strcmp(n, "bootdevice")); mkdir_calls++; return &fake_dir;
}
static struct proc_dir_entry *proc_create_single_data(const char *n, int mode,
        struct proc_dir_entry *p, int (*fn)(struct seq_file *, void *), void *data) {
    (void)n; (void)fn; assert(mode == 0440 && p == &fake_dir && data != NULL);
    create_calls++;
    if (create_calls == fail_create_at) return NULL;
    return &fake_ent;
}
static void proc_set_user(struct proc_dir_entry *e, int uid, int gid) {
    assert(e == &fake_ent && uid == 0 && gid == 1000);
    set_user_calls++;
}
static void proc_remove(struct proc_dir_entry *e) {
    if (e) { assert(e == &fake_dir); remove_calls++; }
}
static unsigned long long get_unaligned_be64(u8 *buf) {
    unsigned long long n = 0;
    for (int i = 0; i < 8; i++) n = n * 256 + buf[i];
    return n;
}
static int ufs_read_user_param(void *host, int desc, int index, int offset, u8 *buf, int len) {
    if (!host) return -EBUSY;
    assert(index == 0);
    if (desc == 1) {
        assert(offset == 4 && len == 8);
        /* 256 GB in 512-byte sectors = 500,000,000 = 0x1DCD6500 */
        memcpy(buf, (u8[]){0, 0, 0, 1, 0, 0, 0, 2}, 8);
    } else {
        assert(desc == 2 && len == 1);
        *buf = (u8[]){0, 0, 1, 9, 10}[offset];
    }
    return 0;
}
'''

main_c = r'''
int main(void) {
    const char *names[] = {"size", "life_time_est_typ_a", "life_time_est_typ_b", "pre_eol_info"};
    const char *values[] = {"4294967298\n", "0x09\n", "0x0A\n", "0x01\n"};
    for (int i = 0; i < 4; i++) {
        entry.d_name.name = names[i];
        output.private = &file;
        assert(honor_ufs_show(&output, NULL) == 0 && !strcmp(output.buf, values[i]));
        output.private = NULL;
        assert(honor_ufs_show(&output, NULL) == -EBUSY);
    }
    entry.d_name.name = "wb_enable";
    assert(honor_ufs_show(&output, NULL) == -ENOENT);

    struct ufs_hba h1 = {1}, h2 = {2};
    struct device d_null = {0, NULL}, d1 = {1, &h1}, d2 = {2, &h2};

    /* Null drvdata ignored safely */
    ufs_sysfs_add_nodes(&d_null);
    assert(mkdir_calls == 0 && honor_bootdevice == NULL);

    /* Partial creation failure rolls back cleanly */
    fail_create_at = 3;
    ufs_sysfs_add_nodes(&d1);
    assert(mkdir_calls == 1 && create_calls == 3 && remove_calls == 1 && honor_bootdevice == NULL && honor_ufs_dev == NULL);
    fail_create_at = -1;

    /* Normal registration + second host ignored + foreign remove ignored + owner remove cleans up */
    ufs_sysfs_add_nodes(&d1);
    assert(mkdir_calls == 2 && create_calls == 7 && set_user_calls == 6 && honor_ufs_dev == &d1);
    ufs_sysfs_add_nodes(&d2);
    assert(mkdir_calls == 2 && honor_ufs_dev == &d1);
    ufs_sysfs_remove_nodes(&d2);
    assert(remove_calls == 1 && honor_bootdevice != NULL && honor_ufs_dev == &d1);
    ufs_sysfs_remove_nodes(&d1);
    assert(remove_calls == 2 && honor_bootdevice == NULL && honor_ufs_dev == NULL);

    puts("R6 UFS callback + lifetime guard: 4 formats, 4 busy errors, unknown rejected, rollback & owner checks passed");
    return 0;
}
'''

with TemporaryDirectory(dir=D) as tmp:
    exe = Path(tmp) / 'test_r6'
    run('cc', '-x', 'c', '-Werror', '-Wall', '-Wformat', '-o', exe, '-',
        input=(constants + mock + show_body + life_body + main_c).encode())
    print(run(exe, text=True).strip())
