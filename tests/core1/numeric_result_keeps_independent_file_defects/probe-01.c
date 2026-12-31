
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <unistd.h>

ssize_t observe_read(int fd, void *byte, size_t count) {
    if (getenv("SCHEPFUNG_TEST_READ_FAILURE")) {
        errno = EIO;
        return -1;
    }
    return read(fd, byte, count);
}

int observe_close(int fd) {
    if (close(fd) != 0 || fcntl(fd, F_GETFD) != -1 || errno != EBADF) _Exit(98);
    if (getenv("SCHEPFUNG_TEST_CLOSE_FAILURE")) {
        errno = ENOSPC;
        return -1;
    }
    return 0;
}
