/* Independently inject each of five failures into each of three sequential scopes. */
#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/resource.h>
static int target, mode, attempt, alloc_calls, tracked_fd, opened, closed, reads;
static void *fault_alloc(size_t n,size_t s) {
    ++alloc_calls;
    if(attempt==target && mode==alloc_calls && mode<=2) return NULL;
    return calloc(n,s);
}
static int fault_open(const char *path,int flags,...) {
    assert(!(flags&O_CREAT));assert(tracked_fd==-1);++attempt;alloc_calls=0;
    if(attempt==target && mode==5){errno=ENOENT;return -1;}
    int fd=open(path,flags);assert(fd>=0);tracked_fd=fd;++opened;return fd;
}
static ssize_t fault_read(int fd,void *buf,size_t count) {
    if(fd==tracked_fd){++reads;if(attempt==target&&mode==3){errno=EIO;return -1;}}
    return read(fd,buf,count);
}
static int fault_close(int fd) {
    if(fd==tracked_fd){++closed;tracked_fd=-1;int rc=close(fd);assert(!rc);if(attempt==target&&mode==4){errno=EIO;return -1;}return rc;}
    return close(fd);
}
#define IDIOM_RABI_ALLOC(n,s) fault_alloc((n),(s))
#define open fault_open
#define read fault_read
#define close fault_close
#define main r55_generated_main
#include R55_EMISSION
#undef main
#undef close
#undef read
#undef open
int main(int argc,char **argv){
    assert(argc==3);target=atoi(argv[1]);mode=atoi(argv[2]);assert(target>=1&&target<=3&&mode>=0&&mode<=5);
    struct rlimit limit={32,32};assert(!setrlimit(RLIMIT_NOFILE,&limit));
    int sentinel=open("/dev/null",O_RDONLY);assert(sentinel>=0);
    for(int i=0;i<40;++i){
        attempt=alloc_calls=opened=closed=reads=0;tracked_fd=-1;
        assert(r55_generated_main(argc,argv)==0);
        assert(fcntl(sentinel,F_GETFD)>=0);assert(attempt==3&&tracked_fd==-1);
        assert(opened==3-(mode==5)&&closed==opened);
        assert(reads==3-(mode==1||mode==2||mode==5));
    }
    assert(!close(sentinel));return 0;
}
