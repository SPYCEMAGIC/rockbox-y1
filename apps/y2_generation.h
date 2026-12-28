/* Modified for the Y2 player, 2026-12-28. See the branch README and Git history. */
/* SPDX-License-Identifier: GPL-2.0-or-later
 * Included by tagcache.c for Android only. Single writer. Legacy files stay
 * in place. A and B alternate, with one rename as the publication point.
 */
static int y2_slot;
static bool y2_blocked;

static bool y2_path(char *dst, size_t size, int slot)
{
    int n = snprintf(dst, size, "%s%s", y2_root,
                     slot == 1 ? "/.y2-a" : slot == 2 ? "/.y2-b" : "");
    return n > 0 && (size_t)n < size;
}

static bool y2_distinct(const char *first, const char *other)
{
    int a = open(first, O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
    if (a < 0)
        return false;
    int b = open(other, O_RDONLY | O_DIRECTORY | O_NOFOLLOW);
    bool ok = b >= 0 && fsamefile(a, b) == 0;
    if (b >= 0)
        close(b);
    close(a);
    return ok;
}

static int y2_read_slot(void)
{
    char path[MAX_PATH], data[5];
    int fd = open_pathfmt(path, sizeof(path), O_RDONLY | O_NOFOLLOW, "%s/database.y2", y2_root);
    if (fd < 0)
    {
        if (errno != ENOENT)
            return -1;
        /* Only a pristine root can migrate from the legacy layout. */
        for (int slot = 1; slot <= 2; slot++)
        {
            if (!y2_path(path, sizeof(path), slot))
                return -1;
            fd = open(path, O_RDONLY | O_NOFOLLOW);
            if (fd >= 0)
            {
                close(fd);
                return -1;
            }
            if (errno != ENOENT)
                return -1;
        }
        return 0;
    }
    ssize_t n = read(fd, data, sizeof(data));
    if (close(fd) || n != 4 || memcmp(data, "Y2:", 3))
        return -1;
    return data[3] == 'L' ? 0 : data[3] == 'A' ? 1 : data[3] == 'B' ? 2 : -1;
}

static bool y2_select(void)
{
    strlcpy(y2_root, tc_stat.db_path, sizeof(y2_root));
    y2_slot = y2_read_slot();
    return y2_slot >= 0 && y2_path(tc_stat.db_path, sizeof(tc_stat.db_path), y2_slot)
        && (!y2_slot || y2_distinct(tc_stat.db_path, y2_root));
}

static bool y2_sync_dir(const char *path)
{
    int fd = open(path, O_RDONLY | O_DIRECTORY);
    if (fd < 0)
        return false;
    int rc = fsync(fd);
    return close(fd) == 0 && rc == 0;
}

static bool y2_copy(const char *name, const char *dest)
{
    static unsigned char block[8192];
    int in = open_db_fd(name, O_RDONLY);
    if (in < 0)
        return false;
    int out = open(dest, O_WRONLY | O_CREAT | O_EXCL, 0666);
    bool ok = out >= 0;
    while (ok)
    {
        ssize_t n = read(in, block, sizeof(block));
        if (!n)
            break;
        ok = n > 0 && write(out, block, n) == n && !check_event_queue();
        do_timed_yield();
    }
    if (out >= 0 && close(out))
        ok = false;
    return close(in) == 0 && ok;
}

static bool y2_stage(const char *dir, bool copy, bool resume)
{
    if (mkdir(y2_root) < 0 && errno != EEXIST)
        return false;
    if (!y2_slot)
    {
        char path[MAX_PATH];
        int fd = open_pathfmt(path, sizeof(path), O_WRONLY | O_CREAT | O_EXCL,
                              "%s/database.y2", y2_root);
        if (fd >= 0)
        {
            bool ok = write(fd, "Y2:L", 4) == 4 && fsync(fd) == 0;
            if (close(fd) || !ok || !y2_sync_dir(y2_root))
                return false;
        }
        else if (errno != EEXIST || y2_read_slot() != 0)
            return false;
    }
    if (mkdir(dir) < 0 && errno != EEXIST)
        return false;
    if (!y2_distinct(dir, y2_root) || !y2_distinct(dir, tc_stat.db_path))
        return false;
    for (int i = -3; i < TAG_COUNT; ++i)
    {
        if (i >= 0 && TAGCACHE_IS_NUMERIC(i))
            continue;
        char name[40], dst[MAX_PATH];
        if (i < 0)
            strlcpy(name, i == -3 ? TAGCACHE_FILE_REBUILD :
                    i == -2 ? TAGCACHE_FILE_TEMP : TAGCACHE_FILE_MASTER, sizeof(name));
        else
            snprintf(name, sizeof(name), TAGCACHE_FILE_INDEX, i);
        int n = snprintf(dst, sizeof(dst), "%s/%s", dir, name);
        if (n < 0 || (size_t)n >= sizeof(dst))
            return false;
        if (remove(dst) < 0 && errno != ENOENT)
            return false;
        if (((copy && i >= -1) || (resume && i == -2)) && !y2_copy(name, dst))
            return false;
    }
    return true;
}

/* Validate disk lengths as well as magic/dirty flags, then flush each file. */
static bool y2_validate(bool sync)
{
    if (!check_all_headers() || current_tcmh.tch.entry_count < 0)
        return false;
    for (int i = -1; i < TAG_COUNT; ++i)
    {
        if (i >= 0 && TAGCACHE_IS_NUMERIC(i))
            continue;
        struct tagcache_header hdr;
        int fd = i < 0 ? open_db_fd(TAGCACHE_FILE_MASTER, sync ? O_RDWR : O_RDONLY)
                       : open_tag_fd(&hdr, i, sync);
        if (fd < 0)
            return false;
        int64_t expected = i < 0 ? (int64_t)sizeof(struct master_header)
            + (int64_t)current_tcmh.tch.entry_count * sizeof(struct index_entry)
            : (int64_t)sizeof(hdr) + hdr.datasize;
        bool ok = (i < 0 || (hdr.datasize >= 0 && hdr.entry_count >= 0)) &&
                  filesize(fd) == expected && (!sync || fsync(fd) == 0);
        if (close(fd) || !ok)
            return false;
    }
    return true;
}

static bool y2_publish(int slot)
{
    char tmp[MAX_PATH], path[MAX_PATH];
    if (!y2_validate(true) || !y2_sync_dir(tc_stat.db_path) ||
        y2_read_slot() != y2_slot || check_event_queue())
        return false;
    snprintf(tmp, sizeof(tmp), "%s/database.y2.tmp", y2_root);
    snprintf(path, sizeof(path), "%s/database.y2", y2_root);
    if (remove(tmp) < 0 && errno != ENOENT)
        return false;
    int fd = open(tmp, O_CREAT | O_WRONLY | O_EXCL, 0666);
    if (fd < 0)
        return false;
    bool ok = write(fd, slot == 1 ? "Y2:A" : "Y2:B", 4) == 4 && fsync(fd) == 0;
    if (close(fd) || !ok || !y2_sync_dir(y2_root) || rename(tmp, path))
        return false;
    y2_slot = slot;
    /* Never reuse either slot when durability after rename is uncertain. */
    if (!y2_sync_dir(y2_root))
        y2_blocked = true;
    return true;
}
