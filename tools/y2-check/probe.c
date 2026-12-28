/* Modified for the Y2 player, 2026-12-28. See the branch README and Git history. */
/* Offline harness around Rockbox's own host CLI. Never run on mounted media. */
#include <sys/resource.h>
#include <stdlib.h>
#define main db_main
#include "database.c"
#undef main
#include "settings.h"
struct user_settings global_settings;

static void report_usage(void)
{
    struct rusage usage;
    if (getrusage(RUSAGE_SELF, &usage) == 0)
        fprintf(stderr, "%ld maximum resident set size\n", usage.ru_maxrss);
}

int main(int argc, char **argv)
{
    FILE *marker = fopen(".y2-host-fixture", "r");
    if (!marker || argc != 2)
        return 2;
    fclose(marker);
    atexit(report_usage);
    if (!strcmp(argv[1], "scan"))
        return db_main(argc, argv);
    if (strcmp(argv[1], "browse"))
        return 2;
    tagcache_init();
    struct tagcache_search search;
    if (!tagcache_is_usable() || !tagcache_search(&search, tag_filename))
        return 3;
    int result = 0;
    char path[TAGCACHE_BUFSZ], title[TAGCACHE_BUFSZ], artist[TAGCACHE_BUFSZ], album[TAGCACHE_BUFSZ];
    while (tagcache_get_next(&search, path, sizeof(path))) {
        if (!path[0]) continue; /* Tombstone written by delete_entry(). */
        if (!tagcache_retrieve(&search, search.idx_id, tag_title, title, sizeof(title)) ||
            !tagcache_retrieve(&search, search.idx_id, tag_artist, artist, sizeof(artist)) ||
            !tagcache_retrieve(&search, search.idx_id, tag_album, album, sizeof(album))) {
            result = 4;
            break;
        }
        printf("%s\t%s\t%s\t%s\n", path, title, artist, album);
    }
    tagcache_search_finish(&search);
    return result;
}
