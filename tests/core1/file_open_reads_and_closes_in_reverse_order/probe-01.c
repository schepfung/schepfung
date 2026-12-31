
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int observe_close(int fd) {
    char marker;
    if (read(fd, &marker, 1) != 1 || close(fd) != 0) _Exit(97);
    if (fcntl(fd, F_GETFD) != -1 || errno != EBADF) _Exit(98);
    printf("%c\n", marker);
    if (marker == 'B' && getenv("SCHEPFUNG_TEST_CLOSE_FAILURE")) {
        errno = EIO;
        return -1;
    }
    return 0;
}
