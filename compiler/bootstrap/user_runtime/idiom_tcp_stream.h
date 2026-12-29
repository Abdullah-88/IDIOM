#ifndef IDIOM_TCP_STREAM_H
#define IDIOM_TCP_STREAM_H
/* Linux synchronous TCP streams for trusted runtime clients. A slot of the
 * reserved type owns a socket until explicit release or frame unwind. */
#include "idiom_resource_abi.h"
#include <sys/socket.h>
#include <sys/time.h>
#include <netinet/in.h>
#include <errno.h>
#include <unistd.h>
#include <stdlib.h>
#define IDIOM_TCP_TYPE UINT64_C(0x4944494f4d544350)
struct idiom_tcp_payload {int fd;};
static void idiom_tcp_drop(void *p){
    struct idiom_tcp_payload *s=p;
    (void)close(s->fd);
    free(s);
}
/* Address in network order. Port in host order. No output on failure.
 * The timeout applies to each blocking syscall, not the whole conversation. */
static int idiom_tcp_connect4(idiom_rabi_frame frame,size_t slot,struct in_addr address,
                              uint16_t port,unsigned timeout_ms,idiom_rabi_owner *out){
    if(!out||!port||!timeout_ms||timeout_ms>60000)return EINVAL;
    struct idiom_tcp_payload *s=malloc(sizeof *s);
    if(!s)return ENOMEM;
    s->fd=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC,0);
    if(s->fd<0){int err=errno;free(s);return err;}
    struct sockaddr_in peer={.sin_family=AF_INET,.sin_port=htons(port),.sin_addr=address};
    struct timeval t={.tv_sec=timeout_ms/1000,.tv_usec=(timeout_ms%1000)*1000};
    if(setsockopt(s->fd,SOL_SOCKET,SO_SNDTIMEO,&t,sizeof t)||
       setsockopt(s->fd,SOL_SOCKET,SO_RCVTIMEO,&t,sizeof t)||
       connect(s->fd,(struct sockaddr *)&peer,sizeof peer)){
        int err=errno;idiom_tcp_drop(s);return err;
    }
    idiom_rabi_status rc=idiom_rabi_adopt(frame,slot,IDIOM_TCP_TYPE,s,idiom_tcp_drop,out);
    if(rc!=IDIOM_RABI_OK){idiom_tcp_drop(s);return rc==IDIOM_RABI_BUSY?EBUSY:EINVAL;}
    return 0;
}
struct idiom_tcp_io {
    const void *src;
    void *dst;
    size_t length,done;
    int error;
};
static void idiom_tcp_visit(void *ptr,void *context){
    struct idiom_tcp_io *io=context;
    int fd=((struct idiom_tcp_payload *)ptr)->fd;
    while(io->done<io->length){
        ssize_t n=io->src?send(fd,(const unsigned char *)io->src+io->done,io->length-io->done,MSG_NOSIGNAL)
                         :recv(fd,io->dst,io->length,0);
        if(n<0&&errno==EINTR)continue;
        if(n<0){io->error=errno;break;}
        if(n==0){if(io->src)io->error=EPIPE;break;}
        io->done+=(size_t)n;
        if(io->dst)break;
    }
}
static int idiom_tcp_transfer(idiom_rabi_owner h,struct idiom_tcp_io io,size_t *done){
    if(!done||(!io.src&&!io.dst)||io.length>16777216)return EINVAL;
    *done=0;
    idiom_rabi_loan loan;
    idiom_rabi_status status=idiom_rabi_borrow_exclusive(h,IDIOM_TCP_TYPE,&loan);
    if(status!=IDIOM_RABI_OK)return status==IDIOM_RABI_BUSY?EBUSY:EBADF;
    status=idiom_rabi_visit_exclusive(loan,IDIOM_TCP_TYPE,idiom_tcp_visit,&io);
    if(idiom_rabi_end_loan(loan,IDIOM_TCP_TYPE)!=IDIOM_RABI_OK||status!=IDIOM_RABI_OK)return EBADF;
    *done=io.done;return io.error;
}
static int idiom_tcp_write_all(idiom_rabi_owner h,const void *src,size_t n,size_t *done){
    return idiom_tcp_transfer(h,(struct idiom_tcp_io){.src=src,.length=n},done);
}
static int idiom_tcp_read_some(idiom_rabi_owner h,void *dst,size_t n,size_t *done){
    return idiom_tcp_transfer(h,(struct idiom_tcp_io){.dst=dst,.length=n},done);
}
#endif
