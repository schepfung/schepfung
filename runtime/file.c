#define _POSIX_C_SOURCE 200809L

#include "file.h"

#include <errno.h>
#include <fcntl.h>
#include <signal.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <unistd.h>

int sch_file_open(const char *path, enum sch_file_access access,
                  enum sch_file_existence existence, enum sch_file_write_mode mode,
                  int *descriptor)
{
    int flags;
    switch (access) {
    case SCH_FILE_READ:
        if (existence != SCH_FILE_OPEN_EXISTING || mode != SCH_FILE_OVERWRITE_FROM_START) {
            return EINVAL;
        }
        flags = O_RDONLY;
        break;
    case SCH_FILE_WRITE:
        flags = O_WRONLY;
        break;
    case SCH_FILE_READ_WRITE:
        flags = O_RDWR;
        break;
    default:
        return EINVAL;
    }

    switch (existence) {
    case SCH_FILE_OPEN_EXISTING: break;
    case SCH_FILE_CREATE_IF_MISSING: flags |= O_CREAT; break;
    case SCH_FILE_CREATE_NEW: flags |= O_CREAT | O_EXCL; break;
    default: return EINVAL;
    }

    switch (mode) {
    case SCH_FILE_OVERWRITE_FROM_START: break;
    case SCH_FILE_TRUNCATE: flags |= O_TRUNC; break;
    case SCH_FILE_APPEND: flags |= O_APPEND; break;
    default: return EINVAL;
    }

    int opened;
    do {
        opened = open(path, flags | O_CLOEXEC, 0666);
    } while (opened == -1 && errno == EINTR);
    if (opened == -1) {
        return errno;
    }
    *descriptor = opened;
    return 0;
}

/* Core strings carry a byte length and can contain embedded NUL bytes. */
int sch_file_open_path(const char *path, size_t length, enum sch_file_access access,
                       enum sch_file_existence existence, enum sch_file_write_mode mode,
                       int *descriptor)
{
    if (length == SIZE_MAX || memchr(path, '\0', length) != NULL) {
        return EINVAL;
    }

    char *terminated = malloc(length + 1);
    if (terminated == NULL) {
        return ENOMEM;
    }
    memcpy(terminated, path, length);
    terminated[length] = '\0';
    int error = sch_file_open(terminated, access, existence, mode, descriptor);
    free(terminated);
    return error;
}

int sch_file_read_byte(int descriptor, int *byte_or_eof)
{
    uint8_t byte;
    ssize_t count;
    do {
        count = read(descriptor, &byte, sizeof byte);
    } while (count == -1 && errno == EINTR);
    if (count == -1) {
        return errno;
    }
    *byte_or_eof = count == 0 ? -1 : byte;
    return 0;
}

int sch_file_write_byte(int descriptor, uint8_t byte)
{
    ssize_t count;
    do {
        count = write(descriptor, &byte, sizeof byte);
    } while (count == -1 && errno == EINTR);
    if (count == -1) {
        return errno;
    }
    return count == sizeof byte ? 0 : EIO;
}

int sch_file_close(int descriptor)
{
    return close(descriptor) == 0 ? 0 : errno;
}

struct sch_file_owner {
    struct sch_file_owner *next;
    struct sch_file_owner *retained_next;
    int descriptor;
    int close_error;
};

static struct sch_file_owner *owners;

struct sch_file_owner *sch_file_scope_mark(void)
{
    return owners;
}

/* Core String stores a scalar count followed by one i32 cell per UTF-8 byte.
 * The compiler validates UTF-8 when building a String. */
int sch_file_open_core_string(const int32_t *text, int access, int existence, int mode)
{
    size_t length = 0;
    const int32_t *bytes = text + 1;
    for (int32_t i = 0; i < text[0]; ++i) {
        int32_t head = bytes[length];
        length += head < 0x80 ? 1 : head < 0xe0 ? 2 : head < 0xf0 ? 3 : 4;
    }

    char *path = malloc(length + 1);
    struct sch_file_owner *owner = malloc(sizeof *owner);
    if (path == NULL || owner == NULL) {
        free(owner);
        free(path);
        return -ENOMEM;
    }
    for (size_t index = 0; index < length; ++index) {
        if (bytes[index] == 0) {
            free(owner);
            free(path);
            return -EINVAL;
        }
        path[index] = (char)bytes[index];
    }
    path[length] = '\0';

    int descriptor;
    int error = sch_file_open(path, access, existence, mode, &descriptor);
    free(path);
    if (error != 0) {
        free(owner);
        return -error;
    }
    owner->descriptor = descriptor;
    owner->next = owners;
    owners = owner;
    return descriptor;
}

int sch_file_write_core_byte(int descriptor, int byte)
{
    if (byte < 0 || byte > UINT8_MAX) {
        return EINVAL;
    }

    /* Core owns the process signal disposition. Report EPIPE through
     * WriteError even when a pipe reader has already disconnected. */
    static int handles_broken_pipes;
    if (!handles_broken_pipes) {
        struct sigaction action = {0};
        action.sa_handler = SIG_IGN;
        sigemptyset(&action.sa_mask);
        if (sigaction(SIGPIPE, &action, NULL) == -1) {
            return errno;
        }
        handles_broken_pipes = 1;
    }

    /* Standard stream handles are distinct from owned file descriptors.
     * Flush only the corresponding stdio stream to preserve print order. */
    if (descriptor == -STDOUT_FILENO - 1) {
        if (fflush(stdout) == EOF) {
            return errno;
        }
        descriptor = STDOUT_FILENO;
    } else if (descriptor == -STDERR_FILENO - 1) {
        if (fflush(stderr) == EOF) {
            return errno;
        }
        descriptor = STDERR_FILENO;
    }
    return sch_file_write_byte(descriptor, (uint8_t)byte);
}

struct sch_file_owner *sch_file_scope_release(struct sch_file_owner *mark)
{
    struct sch_file_owner *failures = NULL;
    struct sch_file_owner **tail = &failures;
    while (owners != mark) {
        struct sch_file_owner *owner = owners;
        owners = owner->next;
        owner->close_error = sch_file_close(owner->descriptor);
        if (owner->close_error == 0) {
            free(owner);
        } else {
            *tail = owner;
            tail = &owner->next;
        }
    }
    *tail = NULL;
    return failures;
}

void sch_file_free_failures(struct sch_file_owner *failures)
{
    while (failures != NULL) {
        struct sch_file_owner *next = failures->next;
        free(failures);
        failures = next;
    }
}

/* Propagated error values are immutable and can be stored or copied by Core.
 * Keep their backing lists alive until process shutdown. */
static struct sch_file_owner *retained_failures;

static void free_retained_failures(void)
{
    while (retained_failures != NULL) {
        struct sch_file_owner *next = retained_failures->retained_next;
        sch_file_free_failures(retained_failures);
        retained_failures = next;
    }
}

void sch_file_retain_failures(struct sch_file_owner *failures)
{
    static int registered;
    if (failures == NULL) {
        return;
    }
    if (!registered) {
        if (atexit(free_retained_failures) != 0) {
            sch_file_free_failures(failures);
            sch_file_free_failures(sch_file_scope_release(NULL));
            exit(1);
        }
        registered = 1;
    }
    failures->retained_next = retained_failures;
    retained_failures = failures;
}

int sch_file_failure_count(const struct sch_file_owner *failures)
{
    int count = 0;
    for (; failures != NULL; failures = failures->next) {
        ++count;
    }
    return count;
}

int sch_file_failure_code_at(const struct sch_file_owner *failures, int index)
{
    while (index > 0 && failures != NULL) {
        failures = failures->next;
        --index;
    }
    if (index < 0 || failures == NULL) {
        sch_file_free_failures(sch_file_scope_release(NULL));
        exit(1);
    }
    return failures->close_error;
}
