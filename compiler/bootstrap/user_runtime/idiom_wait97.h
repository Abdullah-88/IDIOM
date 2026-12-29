#ifndef IDIOM_WAIT97_H
#define IDIOM_WAIT97_H
#include <stdint.h>
#include <errno.h>
#include <time.h>
#include <poll.h>
/* A cancellation descriptor stays readable until its owner resets it.
   Callers supply n+1 poll slots. Socket, pipe and queue descriptors share
   the first n slots. Return a count, zero on timeout, or -1 with errno. */
static int wait96(struct pollfd *fds,size_t n,int cancel,int millis){
    if(!fds||n>=INT32_MAX||millis< -1){errno=EINVAL;return -1;}
    fds[n]=(struct pollfd){cancel,POLLIN,0};
    struct timespec start;
    if(clock_gettime(CLOCK_MONOTONIC,&start))return -1;
    int left=millis;
    for(;;){
        int result=poll(fds,n+1,left);
        if(result>=0){
            if(fds[n].revents){errno=(fds[n].revents&POLLNVAL)?EBADF:ECANCELED;return -1;}
            return result;
        }
        if(errno!=EINTR)return -1;
        if(millis>=0){
            struct timespec now;
            if(clock_gettime(CLOCK_MONOTONIC,&now))return -1;
            int64_t elapsed=((int64_t)(now.tv_sec-start.tv_sec)*1000000000+now.tv_nsec-start.tv_nsec)/1000000;
            if(elapsed>=millis)return 0;
            left=millis-(int)elapsed;
        }
    }
}

static inline int wait_one97(struct pollfd *p,int timeout){
    struct pollfd slots[2]={*p};
    int rc=wait96(slots,1,-1,timeout);
    p->revents=slots[0].revents;
    return rc;
}
#endif
