#ifndef IDIOM_TCP_ASYNC_H
#define IDIOM_TCP_ASYNC_H
#include "idiom_tcp_stream.h"
/* Context-local cooperative transfer. Initialize to zero. Keep the buffer
 * alive and the request at one address through completion or cancellation.
 * A read completes after the first bytes or EOF. A write drains the buffer.
 * Each poll performs at most one nonblocking syscall. */
struct idiom_tcp_request {
    idiom_rabi_loan loan;
    unsigned char *buffer;
    size_t length,done;
    int status;
    bool writing,active;
};
static inline int idiom_tcp_begin(struct idiom_tcp_request *r,idiom_rabi_owner owner,
                                  void *buffer,size_t length,bool writing){
    if(!r||!buffer||!length||length>16777216)return EINVAL;
    if(r->active)return EBUSY;
    idiom_rabi_loan loan;
    idiom_rabi_status rc=idiom_rabi_borrow_exclusive(owner,IDIOM_TCP_TYPE,&loan);
    if(rc!=IDIOM_RABI_OK)return rc==IDIOM_RABI_BUSY?EBUSY:EBADF;
    *r=(struct idiom_tcp_request){loan,buffer,length,0,EINPROGRESS,writing,true};
    return 0;
}
static inline void idiom_tcp_progress(void *payload,void *context){
    struct idiom_tcp_request *r=context;
    int fd=((struct idiom_tcp_payload *)payload)->fd;
    ssize_t n=r->writing?send(fd,r->buffer+r->done,r->length-r->done,MSG_DONTWAIT|MSG_NOSIGNAL)
                         :recv(fd,r->buffer,r->length,MSG_DONTWAIT);
    if(n<0){
        if(errno!=EAGAIN&&errno!=EWOULDBLOCK&&errno!=EINTR)r->status=errno;
        return;
    }
    r->done+=(size_t)n;
    if(!r->writing||r->done==r->length)r->status=0;
    else if(!n)r->status=EPIPE;
}
static inline int idiom_tcp_complete(struct idiom_tcp_request *r){
    if(idiom_rabi_end_loan(r->loan,IDIOM_TCP_TYPE)!=IDIOM_RABI_OK)return EBUSY;
    r->active=false;r->buffer=NULL;
    return r->status;
}
static inline int idiom_tcp_poll_once(struct idiom_tcp_request *r){
    if(!r||!r->active)return EINVAL;
    if(r->status==EINPROGRESS&&idiom_rabi_visit_exclusive(r->loan,IDIOM_TCP_TYPE,idiom_tcp_progress,r)!=IDIOM_RABI_OK)return EBUSY;
    return r->status==EINPROGRESS?EINPROGRESS:idiom_tcp_complete(r);
}
static inline int idiom_tcp_cancel(struct idiom_tcp_request *r){
    if(!r||!r->active)return EINVAL;
    r->status=ECANCELED;
    return idiom_tcp_complete(r);
}
#endif
