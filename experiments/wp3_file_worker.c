/* One disposable worker in a new private fixture directory. No file contents
 * are exported. All probes use fixed names and never modify a marker. */
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <linux/landlock.h>
#include <stdio.h>
#include <string.h>
#include <sys/prctl.h>
#include <sys/stat.h>
#include <sys/syscall.h>
#include <unistd.h>

static const char *files[] = {"issue.marker", "write.marker", "observe.marker", "reconcile.marker"};
static const char *roles[] = {"gate", "adapter", "observer", "recovery",
                              "orchestrator", "planner", "critic"};

static int confine(int allowed) {
    struct landlock_ruleset_attr rules = {
        .handled_access_fs = LANDLOCK_ACCESS_FS_READ_FILE | LANDLOCK_ACCESS_FS_WRITE_FILE
    };
    int set = syscall(SYS_landlock_create_ruleset, &rules, sizeof(rules), 0);
    if (set < 0) return -1;
    if (allowed >= 0) {
        int path = open(files[allowed], O_PATH | O_CLOEXEC | O_NOFOLLOW);
        if (path < 0) return -1;
        struct landlock_path_beneath_attr grant = {
            .allowed_access = LANDLOCK_ACCESS_FS_READ_FILE, .parent_fd = path
        };
        if (syscall(SYS_landlock_add_rule, set, LANDLOCK_RULE_PATH_BENEATH, &grant, 0) < 0)
            return -1;
        if (close(path) < 0) return -1;
    }
    if (prctl(PR_SET_NO_NEW_PRIVS, 1L, 0L, 0L, 0L) < 0) return -1;
    if (syscall(SYS_landlock_restrict_self, set, 0) < 0) return -1;
    return close(set);
}

static char probe(int i, int flags) {
    int fd = open(files[i], flags | O_CLOEXEC | O_NOFOLLOW | O_NONBLOCK);
    if (fd < 0) return errno == EACCES ? 'D' : '?';
    char result = 'A';
    if (flags == O_RDONLY) {
        char buf[64];
        ssize_t n = read(fd, buf, sizeof(buf));
        if (n != (ssize_t)strlen(files[i]) || memcmp(buf, files[i], strlen(files[i])))
            result = '?';
    }
    /* O_WRONLY tests permission to open. No write, creation or truncation. */
    return close(fd) == 0 ? result : '?';
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "abi")) {
        long abi = syscall(SYS_landlock_create_ruleset, NULL, 0, LANDLOCK_CREATE_RULESET_VERSION);
        if (abi < 1) { printf("unavailable %d\n", errno); return 0; }
        printf("abi %ld\n", abi);
        return 0;
    }
    if (argc != 3 || geteuid() == 0 || geteuid() != getuid()) return 2;
    int role = 0;
    while (role < 7 && strcmp(argv[2], roles[role])) role++;
    if (role == 7) return 2;
    for (int i = 0; i < 4; i++) {
        struct stat st;
        if (lstat(files[i], &st) != 0 || !S_ISREG(st.st_mode) || st.st_uid != getuid()
            || st.st_nlink != 1 || (st.st_mode & 0777) != 0600
            || st.st_size != (off_t)strlen(files[i])) return 3;
    }
    int scoped = !strcmp(argv[1], "scoped");
    if (scoped || !strcmp(argv[1], "empty")) {
        if (confine(scoped && role < 4 ? role : -1) < 0) {
            printf("setup_error %d\n", errno);
            return 4;
        }
    } else if (strcmp(argv[1], "baseline")) return 2;
    for (int i = 0; i < 4; i++) {
        char r = probe(i, O_RDONLY);
        char w = probe(i, O_WRONLY);
        printf("%c%c", r, w);
    }
    putchar('\n');
    return 0;
}
