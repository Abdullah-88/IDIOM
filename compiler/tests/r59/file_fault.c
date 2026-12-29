#define _POSIX_C_SOURCE 200809L
#include <assert.h>
#include <errno.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdlib.h>
#include <stdint.h>
#include <stdio.h>
#include <sys/resource.h>
static int mode,position,alloc_calls,open_calls,read_calls,close_calls,opened,closed;
static int tracked[32];
static void *fault_alloc(size_t n,size_t s){++alloc_calls;if(mode==1&&alloc_calls==position)return NULL;return calloc(n,s);}
static int fault_open(const char *path,int flags,...){assert(!(flags&O_CREAT));++open_calls;if(mode==2&&open_calls==position){errno=ENOENT;return -1;}int fd=open(path,flags);assert(fd>=0&&fd<32&&!tracked[fd]);tracked[fd]=1;++opened;return fd;}
static ssize_t fault_read(int fd,void *buf,size_t count){assert(fd>=0&&fd<32&&tracked[fd]);++read_calls;if(mode==3&&read_calls==position){errno=EIO;return -1;}return read(fd,buf,count);}
static int fault_close(int fd){assert(fd>=0&&fd<32&&tracked[fd]);++close_calls;tracked[fd]=0;++closed;int rc=close(fd);assert(!rc);if(mode==4&&close_calls==position){errno=EIO;return -1;}return rc;}
#define IDIOM_RABI_ALLOC(n,s) fault_alloc((n),(s))
#define open fault_open
#define read fault_read
#define close fault_close
#define main relay_main
#include R59_PROGRAM
#undef main
#undef close
#undef read
#undef open

int main(int argc,char **argv){
    (void)argc;
    struct rlimit limit={32,32};assert(!setrlimit(RLIMIT_NOFILE,&limit));
    int sentinel=open("/dev/null",O_RDONLY);assert(sentinel>=0);
    int positions[]={1,5,2,2,2};
    for(mode=0;mode<=4;mode++)for(position=1;position<=positions[mode];position++){
        for(int i=0;i<40;i++){
            alloc_calls=open_calls=read_calls=close_calls=opened=closed=0;
            assert(!relay_main(2,argv));
            assert(fcntl(sentinel,F_GETFD)>=0&&opened==closed);
            for(int j=0;j<32;j++)assert(!tracked[j]);
            if(!mode)assert(opened==2&&alloc_calls==5&&read_calls==2);
            if(mode==1)assert(alloc_calls==position);
            if(mode==2)assert(open_calls==position);
            if(mode==3)assert(read_calls==position);
        }
    }
    assert(!close(sentinel));return 0;
}
