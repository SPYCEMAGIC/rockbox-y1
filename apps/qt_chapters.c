/* Modified for the Y2 player, 2026-12-28. See the branch README and Git history. */
/* SPDX-License-Identifier: GPL-2.0-or-later
 * QuickTime chapter tracks for Rockbox hosted playback.
 *
 * Follow the audio track's chap reference, never an arbitrary text track.
 * Support one unfragmented mdat with an unshifted chapter timeline.
 * See https://developer.apple.com/documentation/quicktime-file-format/chapter_lists
 */
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "config.h"
#include "file.h"
#include "cuesheet.h"
#include "string-extra.h"

struct reader
{
    int fd;
    unsigned budget;
};

struct box
{
    uint32_t pos; /* first payload byte */
    uint32_t len;
};

static uint32_t be32(const unsigned char *p)
{
    return (uint32_t)p[0] << 24 | (uint32_t)p[1] << 16 |
           (uint32_t)p[2] << 8 | p[3];
}

static bool fetch(struct reader *r, struct box b, uint32_t at, void *dst, uint32_t n)
{
    if (at > b.len || n > b.len - at || !r->budget)
        return false;
    r->budget--;
    off_t pos = b.pos + at;
    return lseek(r->fd, pos, SEEK_SET) == pos && read(r->fd, dst, n) == (ssize_t)n;
}

static bool word(struct reader *r, struct box b, uint32_t at, uint32_t *out)
{
    unsigned char data[4];
    if (!fetch(r, b, at, data, sizeof(data)))
        return false;
    *out = be32(data);
    return true;
}

/* Consume complete sibling boxes, excluding the outer header from a match.
 * Reject extended sizes as the existing MP4 reader is limited to 32 bits. */
static bool next(struct reader *r, struct box *range, const char *kind, struct box *out)
{
    unsigned char head[8];
    while (range->len)
    {
        if (!fetch(r, *range, 0, head, sizeof(head)))
            break;
        uint32_t n = be32(head);
        if (!n)
            n = range->len;
        if (n < 8 || n > range->len)
            break;
        range->pos += n;
        range->len -= n;
        if (memcmp(head + 4, kind, 4) == 0)
        {
            *out = (struct box){range->pos - n + 8, n - 8};
            return true;
        }
    }
    if (range->len)
        r->budget = 0; /* distinguish malformed optional data from absence */
    return false;
}

static bool find(struct reader *r, struct box range, const char *kind, struct box *out)
{
    return next(r, &range, kind, out);
}

static bool handler(struct reader *r, struct box media, const char *kind)
{
    struct box h;
    char name[4];
    return find(r, media, "hdlr", &h) && fetch(r, h, 8, name, 4) &&
           !memcmp(name, kind, 4);
}

/* Both tkhd.track_ID and mdhd.timescale follow the two date fields. */
static bool dated_word(struct reader *r, struct box b, uint32_t *out)
{
    unsigned char version;
    return fetch(r, b, 0, &version, 1) && version <= 1 &&
           word(r, b, version ? 20 : 12, out);
}

static bool chapter_reference(struct reader *r, struct box movie, uint32_t *id)
{
    struct box track, h, media, refs, chap;
    uint32_t flags;
    while (next(r, &movie, "trak", &track))
    {
        if (find(r, track, "tkhd", &h) && word(r, h, 0, &flags) && (flags & 1) &&
            find(r, track, "mdia", &media) && handler(r, media, "soun") &&
            find(r, track, "tref", &refs) && find(r, refs, "chap", &chap) &&
            chap.len && !(chap.len % 4) && word(r, chap, 0, id) && *id)
            return true;
    }
    return false;
}

static bool unshifted(struct reader *r, struct box track)
{
    struct box edits, list;
    uint32_t entries, start, rate;
    unsigned char version;
    if (!find(r, track, "edts", &edits))
        return r->budget != 0;
    if (!find(r, edits, "elst", &list) || !fetch(r, list, 0, &version, 1) ||
        version > 1 || !word(r, list, 4, &entries) || entries != 1)
        return false;
    if (version && (!word(r, list, 16, &start) || start))
        return false;
    return word(r, list, version ? 20 : 12, &start) && !start &&
           word(r, list, version ? 24 : 16, &rate) && rate == 65536;
}

static bool chapter_table(struct reader *r, struct box movie, uint32_t id,
                          struct box *table, uint32_t *scale)
{
    struct box track, header, media, timing, info;
    uint32_t track_id;
    while (next(r, &movie, "trak", &track))
    {
        if (!find(r, track, "tkhd", &header) ||
            !dated_word(r, header, &track_id) || track_id != id)
            continue;
        return unshifted(r, track) && find(r, track, "mdia", &media) &&
               handler(r, media, "text") && find(r, media, "mdhd", &timing) &&
               dated_word(r, timing, scale) && *scale &&
               find(r, media, "minf", &info) && find(r, info, "stbl", table);
    }
    return false;
}

static bool read_times(struct reader *r, struct box table, struct cuesheet *cue,
                       unsigned count, uint32_t scale, unsigned long duration)
{
    struct box times;
    uint32_t runs;
    if (!find(r, table, "stts", &times) || !word(r, times, 4, &runs) ||
        runs > count || times.len != 8 + 8*runs)
        return false;

    uint64_t elapsed = 0;
    unsigned sample = 0;
    for (unsigned i = 0; i < runs; i++)
    {
        unsigned char row[8];
        if (!fetch(r, times, 8 + 8*i, row, sizeof(row)))
            return false;
        uint32_t n = be32(row), delta = be32(row + 4);
        if (!n || n > count - sample || !delta)
            return false;
        while (n--)
        {
            uint64_t ms = elapsed * 1000 / scale;
            if (ms >= duration || (sample && ms <= cue->tracks[sample-1].offset))
                return false;
            cue->tracks[sample++].offset = (unsigned long)ms;
            elapsed += delta;
        }
    }
    return sample == count;
}

static bool read_title(struct reader *r, struct box data, struct cue_track_info *track,
                       uint32_t start, uint32_t size, unsigned number)
{
    unsigned char buf[255];
    if (start < data.pos || start - data.pos > data.len ||
        size > data.len - (start - data.pos) || size < 2)
        return false;
    struct box sample = { start, size };
    if (!fetch(r, sample, 0, buf, 2))
        return false;
    unsigned n = ((unsigned)buf[0] << 8) | buf[1];
    if (n > sizeof(buf) || (n && !fetch(r, sample, 2, buf, n)) ||
        !cue_decode_title(track->title, sizeof(track->title), buf, n))
        return false;
    if (!n)
        snprintf(track->title, sizeof(track->title), "#%u", number);
    return true;
}

static bool read_samples(struct reader *r, struct box table, struct box data,
                         struct box sizes, uint32_t count, struct cuesheet *cue)
{
    struct box map, offsets;
    uint32_t runs, chunks, fixed;
    if (!word(r, sizes, 4, &fixed) || sizes.len != 12 + (fixed ? 0 : 4*count) ||
        !find(r, table, "stsc", &map) || !word(r, map, 4, &runs) ||
        !runs || runs > count || map.len != 8 + 12*runs)
        return false;

    bool wide = !find(r, table, "stco", &offsets);
    unsigned stride = wide ? 8 : 4;
    if ((wide && !find(r, table, "co64", &offsets)) ||
        !word(r, offsets, 4, &chunks) || !chunks || chunks > count ||
        offsets.len != 8 + stride*chunks)
        return false;

    unsigned sample = 0;
    unsigned run = 0;
    uint32_t first = 1, per_chunk = 0;
    for (unsigned i = 1; i <= chunks; i++)
    {
        if (i == first)
        {
            unsigned char row[12];
            if (!fetch(r, map, 8 + 12*run, row, sizeof(row)) ||
                be32(row) != i || be32(row + 8) != 1)
                return false;
            per_chunk = be32(row + 4);
            run++;
            if (run < runs && (!word(r, map, 8 + 12*run, &first) ||
                               first <= i || first > chunks))
                return false;
        }

        uint32_t at = 8 + stride*(i-1), pos, high;
        if (!per_chunk || per_chunk > count - sample ||
            (wide && (!word(r, offsets, at, &high) || high)) ||
            !word(r, offsets, at + stride - 4, &pos))
            return false;
        for (unsigned j = 0; j < per_chunk; j++)
        {
            uint32_t size = fixed;
            if (!size && !word(r, sizes, 12 + 4*sample, &size))
                return false;
            if (!read_title(r, data, &cue->tracks[sample], pos, size, sample+1))
                return false;
            pos += size;
            sample++;
        }
    }
    return sample == count && run == runs;
}

bool parse_qt_chapters(int fd, const struct cuesheet_file *file, struct cuesheet *cue)
{
    off_t length = filesize(fd);
    if (length <= 0 || (uint64_t)length > UINT32_MAX || !file->duration_ms)
        return false;

    /* Bound box traversal and table reads even for files containing thousands
     * of unrelated atoms. No recursion and no allocation by sample count. */
    struct reader reader = {fd, 2048};
    struct reader *r = &reader;
    struct box whole = {0, (uint32_t)length}, movie, media, table, desc, sizes, unused;
    uint32_t id, scale, formats, count, entry_size;
    unsigned char type[4];
    if (!find(r, whole, "moov", &movie) || !find(r, whole, "mdat", &media) ||
        !chapter_reference(r, movie, &id) || !chapter_table(r, movie, id, &table, &scale) ||
        find(r, table, "ctts", &unused) ||
        !find(r, table, "stsd", &desc) || !word(r, desc, 4, &formats) || formats != 1 ||
        !word(r, desc, 8, &entry_size) || entry_size < 16 || entry_size != desc.len - 8 ||
        !fetch(r, desc, 12, type, 4) || (memcmp(type, "text", 4) && memcmp(type, "tx3g", 4)) ||
        !find(r, table, "stsz", &sizes) || !word(r, sizes, 8, &count) ||
        !count || count > MAX_TRACKS)
        return false;

    memset(cue, 0, sizeof(*cue));
    if (!read_times(r, table, cue, count, scale, file->duration_ms) ||
        !read_samples(r, table, media, sizes, count, cue))
        return false;
    strlcpy(cue->path, file->path, sizeof(cue->path));
    strlcpy(cue->file, file->path, sizeof(cue->file));
    const char *base = strrchr(file->path, '/');
    base = base ? base + 1 : file->path;
    cue_decode_title(cue->title, sizeof(cue->title), (const unsigned char *)base, strlen(base));
    cue->curr_track = cue->tracks;
    cue->track_count = count;
    return true;
}
