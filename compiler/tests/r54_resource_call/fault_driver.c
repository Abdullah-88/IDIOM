/* Test-only instrumentation; generated C is included unmodified. */
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/resource.h>
static int fault_mode, alloc_calls, tracked_fd, opened, closed, read_calls;
static void *fault_alloc(size_t n,size_t s) {
    ++alloc_calls;
    if (fault_mode==alloc_calls && fault_mode<=2) return NULL;
    return calloc(n,s);
}
static int fault_open(const char *path,int flags,...) {
    assert(!(flags&O_CREAT));
    assert(!opened);
    if (fault_mode==5) { errno=ENOENT;return -1; }
    int fd=open(path,flags);
    if(fd>=0){tracked_fd=fd;++opened;}
    return fd;
}
static ssize_t fault_read(int fd,void *buf,size_t count) {
    if(fd==tracked_fd){++read_calls;if(fault_mode==3){errno=EIO;return -1;}}
    return read(fd,buf,count);
}
static int fault_close(int fd) {
    if(fd==tracked_fd){++closed;assert(closed==1);int rc=close(fd);if(fault_mode==4&&rc==0){errno=EIO;return -1;}return rc;}
    return close(fd);
}
#define IDIOM_RABI_ALLOC(n,s) fault_alloc((n),(s))
#define open fault_open
#define read fault_read
#define close fault_close
#define main r54_generated_main
#include R54_EMISSION
#undef main
#undef close
#undef read
#undef open
int main(int argc,char **argv) {
    assert(argc==2);fault_mode=atoi(argv[1]);assert(fault_mode>=0&&fault_mode<=5);
    struct rlimit limit={32,32};assert(!setrlimit(RLIMIT_NOFILE,&limit));
    int sentinel=open("/dev/null",O_RDONLY);assert(sentinel>=0);
    for(int i=0;i<40;++i){
        alloc_calls=opened=closed=read_calls=0;tracked_fd=-1;
        assert(r54_generated_main(argc,argv)==0);
        assert(fcntl(sentinel,F_GETFD)>=0);
        if(fault_mode==5)assert(opened==0&&closed==0&&alloc_calls==0&&read_calls==0);
        else {
            assert(opened==1&&closed==1&&tracked_fd>=0);
            assert(fcntl(tracked_fd,F_GETFD)==-1&&errno==EBADF);
            if(fault_mode==1||fault_mode==2)assert(alloc_calls==fault_mode&&read_calls==0);
            else assert(alloc_calls==2&&read_calls==1);
        }
    }
    assert(!close(sentinel));return 0;
}
