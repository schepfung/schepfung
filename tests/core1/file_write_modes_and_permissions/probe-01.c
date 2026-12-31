
#include <errno.h>
#include <unistd.h>

ssize_t observe_write(int fd, const void *bytes, size_t length) {
    if (fd == STDOUT_FILENO || fd == STDERR_FILENO) return write(fd, bytes, length);
    errno = ENOSPC;
    return -1;
}
