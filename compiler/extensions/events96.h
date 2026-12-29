#ifndef IDIOM_EVENTS96_H
#define IDIOM_EVENTS96_H
#include "owned_channel90.h"
#include <sys/eventfd.h>
#include <unistd.h>
#include <errno.h>
#include <poll.h>
#include <time.h>

/* Linux runtime API. The caller owns a stable queue address and joins users
   before destroy. A single event counter represents nonempty OR closed. */
struct queue96 {
    pthread_mutex_t gate;
    int ready;
    bool closed;
    uint64_t family;
    size_t first,used,cap,limit;
    struct message90 *items;
};
static bool open96(struct queue96 *q,uint64_t family){
    if(!q||!family)return false;
    *q=(struct queue96){.family=family,.limit=SIZE_MAX,.ready=eventfd(0,EFD_CLOEXEC|EFD_NONBLOCK)};
    if(q->ready<0)return false;
    if(pthread_mutex_init(&q->gate,NULL)){close(q->ready);return false;}
    return true;
}
static bool signal96(int fd){
    int rc;
    do rc=eventfd_write(fd,1);while(rc<0&&errno==EINTR);
    return rc==0;
}
/* The sender exclusively owns every input until commit. On failure the
   caller may retry or dispose the whole batch, including its first member. */
static enum delivery90 publish96(struct queue96 *q,struct message90 *m,size_t count){
    size_t limit=SIZE_MAX/sizeof *m;
    if(!m||!count||count>limit)return INVALID90;
    for(size_t i=0;i<count;i++){
        if(!m[i].payload||!m[i].dispose||m[i].family!=q->family)return INVALID90;
        for(size_t j=0;j<i;j++)if(m[j].payload==m[i].payload)return INVALID90;
    }
    pthread_mutex_lock(&q->gate);
    enum delivery90 rc=CLOSED90;
    if(q->closed)goto done;
    if(count>q->limit-q->used){rc=BUSY90;goto done;}
    rc=NOMEM90;
    if(count>limit-q->used)goto done;
    size_t need=q->used+count;
    if(need>q->cap){
        size_t cap=q->cap?q->cap:8;
        while(cap<need)cap=cap>limit/2?need:cap*2;
        struct message90 *v=malloc(cap*sizeof *v);
        if(!v)goto done;
        for(size_t i=0;i<q->used;i++)v[i]=q->items[(q->first+i)%q->cap];
        free(q->items);q->items=v;q->first=0;q->cap=cap;
    }
    rc=INVALID90;
    if(!q->used&&!signal96(q->ready))goto done;
    for(size_t i=0;i<count;i++){
        q->items[(q->first+q->used)%q->cap]=m[i];
        q->used++;m[i]=(struct message90){0};
    }
    rc=DELIVERED90;
done:
    pthread_mutex_unlock(&q->gate);
    return rc;
}
static enum delivery90 send96(struct queue96 *q,struct message90 *m){
    return publish96(q,m,1);
}
static enum delivery90 take96(struct queue96 *q,struct message90 *out){
    if(!out||out->payload)return INVALID90;
    pthread_mutex_lock(&q->gate);
    enum delivery90 rc=q->closed?CLOSED90:BUSY90;
    if(q->used){
        if(q->used==1&&!q->closed){
            eventfd_t value;
            int n;do n=eventfd_read(q->ready,&value);while(n<0&&errno==EINTR);
            if(n<0){rc=INVALID90;goto done;}
        }
        *out=q->items[q->first];q->items[q->first]=(struct message90){0};
        q->first=(q->first+1)%q->cap;q->used--;rc=DELIVERED90;
    }
done:
    pthread_mutex_unlock(&q->gate);
    return rc;
}
static bool close96(struct queue96 *q){
    pthread_mutex_lock(&q->gate);
    bool ok=q->closed||q->used||signal96(q->ready);
    if(ok)q->closed=true;
    pthread_mutex_unlock(&q->gate);
    return ok;
}
static void destroy96(struct queue96 *q){
    close96(q);
    struct message90 m={0};
    while(take96(q,&m)==DELIVERED90)drop90(&m);
    close(q->ready);free(q->items);pthread_mutex_destroy(&q->gate);
    *q=(struct queue96){.ready=-1};
}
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
/* Each worker owns its cursor and empty output. Join users before destroy.
   Closed queues remain selectable until drained. EOF means all drained. */
static inline enum delivery90 select_take102(struct queue96 *const *queues,
    size_t n,int cancel,int timeout,size_t *cursor,size_t *index,struct message90 *out){
    if(!queues||!n||n>=INT32_MAX||n>=SIZE_MAX/sizeof(struct pollfd)||
       timeout< -1||!cursor||!index||cursor==index||!out||out->payload)return INVALID90;
    struct pollfd *fds=calloc(n+1,sizeof *fds);
    if(!fds)return NOMEM90;
    enum delivery90 rc=INVALID90;
    for(size_t i=0;i<n;i++){
        if(!queues[i]||queues[i]->ready<0||queues[i]->ready==cancel)goto done;
        fds[i]=(struct pollfd){queues[i]->ready,POLLIN,0};
    }
    struct timespec start,now;
    if(clock_gettime(CLOCK_MONOTONIC,&start))goto done;
    int left=timeout;
    size_t live=n;
    for(;;){
        int r=wait96(fds,n,cancel,left);
        if(r<0){rc=errno==ECANCELED?CANCELLED90:INVALID90;break;}
        if(!r){rc=BUSY90;break;}
        for(size_t j=0;j<n;j++){
            size_t i=(*cursor%n+j)%n;
            if(!fds[i].revents)continue;
            if(fds[i].revents!=POLLIN){rc=INVALID90;goto done;}
            rc=take96(queues[i],out);
            if(rc==DELIVERED90){*index=i;*cursor=(i+1)%n;goto done;}
            if(rc==CLOSED90){
                fds[i].fd=-1;
                if(!--live)goto done;
            }else if(rc!=BUSY90)goto done;
        }
        if(timeout>=0){
            if(clock_gettime(CLOCK_MONOTONIC,&now)){rc=INVALID90;break;}
            int64_t ms=((int64_t)(now.tv_sec-start.tv_sec)*1000000000+now.tv_nsec-start.tv_nsec)/1000000;
            if(ms>=timeout){rc=BUSY90;break;}
            left=timeout-(int)ms;
        }
    }
done:
    free(fds);
    return rc;
}
#endif
