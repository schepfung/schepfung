
#include <errno.h>
#include <fcntl.h>
#include <stdlib.h>
#include <unistd.h>

int sch_file_open_error_reason(int code);

int observe_close(int fd) {
    if (sch_file_open_error_reason(EACCES) != 2 || sch_file_open_error_reason(EPERM) != 2 ||
        sch_file_open_error_reason(EEXIST) != 0)
        _Exit(96);
    char marker;
    if (read(fd, &marker, 1) != 1 || close(fd) != 0) _Exit(97);
    if (fcntl(fd, F_GETFD) != -1 || errno != EBADF) _Exit(98);
    if (!getenv("SCHEPFUNG_TEST_CLOSE_FAILURE")) return 0;
    errno = marker == 'B' ? EIO : ENOSPC;
    return -1;
}
