#define _POSIX_C_SOURCE 200809L

#include <errno.h>
#include <stdio.h>
#include <unistd.h>

/* Run the temporary executable with the source spelling as argv[0]. */
int main(int argc, char **argv)
{
    if (argc < 3)
        return 2;

    execv(argv[1], argv + 2);
    int status = errno == ENOENT ? 127 : 126;
    perror(argv[1]);
    return status;
}
