#ifndef IDIOM_NETWORK_H
#define IDIOM_NETWORK_H
#include "idiom_socket_owner.h"
#include <netdb.h>
#include <arpa/inet.h>
#include <time.h>
#include "idiom_dial.h"
#include <poll.h>
#include <fcntl.h>
#define IDIOM_LISTENER_TYPE UINT64_C(0x4944494f4d4c5354)
static void r61_adopt_socket(idiom_rabi_frame,size_t,int,idiom_rabi_type,idiom_rabi_owner *);
/* The address list is always released before a nonlocal exit. */
static void r68_start(struct idiom_dial *request,const char *endpoint){
    const char *colon=strrchr(endpoint,':');
    if(!colon||colon==endpoint||colon-endpoint>253||!colon[1])r60_socket_error();
    char host[254];memcpy(host,endpoint,(size_t)(colon-endpoint));host[colon-endpoint]=0;
    unsigned port=0;
    for(const char *p=colon+1;*p;p++){
        if(*p<'0'||*p>'9')r60_socket_error();
        port=10*port+(unsigned)(*p-'0');if(port>65535)r60_socket_error();
    }
    if(!port)r60_socket_error();
    int family=AF_UNSPEC;
    if(host[0]=='['){
        size_t n=strlen(host);
        if(n<4||host[n-1]!=']')r60_socket_error();
        host[n-1]=0;
        memmove(host,host+1,n-1);
        family=AF_INET6;
    }else if(strchr(host,':'))r60_socket_error();
    char service[6];
    snprintf(service,sizeof service,"%u",port);
    struct in6_addr numeric;
    if(family==AF_INET6&&inet_pton(AF_INET6,host,&numeric)!=1)r60_socket_error();
    if(idiom_dial_begin(request,host,service))r60_socket_error();
}
static void r68_await(struct idiom_dial *request,idiom_rabi_frame frame,size_t slot,idiom_rabi_owner *out){
    struct timespec start,now;
    if(clock_gettime(CLOCK_MONOTONIC,&start)){
        idiom_dial_cancel(request);r60_socket_error();
    }
    int connected=-1,status;
    while((status=idiom_dial_poll(request,&connected))==EINPROGRESS){
        if(clock_gettime(CLOCK_MONOTONIC,&now)||
           (now.tv_sec-start.tv_sec)*1000000000LL+now.tv_nsec-start.tv_nsec>=3000000000LL){
            idiom_dial_cancel(request);
            r60_socket_error();
        }
        struct pollfd pending={.fd=request->fd,.events=POLLOUT};
        if(poll(&pending,1,request->fd<0?1:10)<0&&errno!=EINTR){
            idiom_dial_cancel(request);
            r60_socket_error();
        }
    }
    if(status)r60_socket_error();
    int flags=fcntl(connected,F_GETFL);
    if(flags<0||fcntl(connected,F_SETFL,flags&~O_NONBLOCK)<0){
        close(connected);r60_socket_error();
    }
    r61_adopt_socket(frame,slot,connected,IDIOM_TCP_TYPE,out);
}
static void r61_connect_name(idiom_rabi_frame frame,size_t slot,const char *endpoint,idiom_rabi_owner *out){
    struct idiom_dial request={0};
    r68_start(&request,endpoint);
    r68_await(&request,frame,slot,out);
}
static void r61_adopt_socket(idiom_rabi_frame f,size_t slot,int fd,idiom_rabi_type type,idiom_rabi_owner *out){
    if(fd<0)r60_socket_error();
    struct idiom_tcp_payload *p=malloc(sizeof *p);
    if(!p){close(fd);r60_socket_error();}
    p->fd=fd;
    struct timeval t={.tv_sec=3};
    if(fcntl(fd,F_SETFD,FD_CLOEXEC)<0||setsockopt(fd,SOL_SOCKET,SO_RCVTIMEO,&t,sizeof t)||
       setsockopt(fd,SOL_SOCKET,SO_SNDTIMEO,&t,sizeof t)||
       idiom_rabi_adopt(f,slot,type,p,idiom_tcp_drop,out)!=IDIOM_RABI_OK){
        idiom_tcp_drop(p);r60_socket_error();
    }
}
static void r61_listen(idiom_rabi_frame f,size_t slot,int64_t port,idiom_rabi_owner *out){
    if(port<0||port>65535)r60_socket_error();
    int fd=socket(AF_INET,SOCK_STREAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
    if(fd<0)r60_socket_error();
    struct sockaddr_in address={.sin_family=AF_INET,.sin_addr={.s_addr=htonl(INADDR_LOOPBACK)},.sin_port=htons((uint16_t)port)};
    if(bind(fd,(struct sockaddr *)&address,sizeof address)||listen(fd,16)){
        close(fd);r60_socket_error();
    }
    r61_adopt_socket(f,slot,fd,IDIOM_LISTENER_TYPE,out);
}
static void r64_listen6(idiom_rabi_frame f,size_t slot,const char *endpoint,idiom_rabi_owner *out){
    if(strncmp(endpoint,"[::1]:",6)||!endpoint[6])r60_socket_error();
    unsigned port=0;
    for(const char *p=endpoint+6;*p;p++){
        if(*p<'0'||*p>'9')r60_socket_error();
        port=port*10+(unsigned)(*p-'0');
        if(port>65535)r60_socket_error();
    }
    int fd=socket(AF_INET6,SOCK_STREAM|SOCK_CLOEXEC|SOCK_NONBLOCK,0);
    if(fd<0)r60_socket_error();
    int on=1;
    struct sockaddr_in6 addr={.sin6_family=AF_INET6,.sin6_addr=IN6ADDR_LOOPBACK_INIT,.sin6_port=htons((uint16_t)port)};
    if(setsockopt(fd,IPPROTO_IPV6,IPV6_V6ONLY,&on,sizeof on)||
       bind(fd,(struct sockaddr *)&addr,sizeof addr)||listen(fd,16)){
        close(fd);r60_socket_error();
    }
    r61_adopt_socket(f,slot,fd,IDIOM_LISTENER_TYPE,out);
}
/* Listener descriptors are nonblocking. An outstanding accept pins the
 * listener until a terminal poll or explicit cancellation. */
struct idiom_accept_request {
    idiom_rabi_loan loan;
    int active,fd,status;
};
static inline int idiom_accept_begin(struct idiom_accept_request *r,idiom_rabi_owner owner){
    if(!r)return EINVAL;
    if(r->active)return EBUSY;
    idiom_rabi_loan loan;
    if(idiom_rabi_borrow_exclusive(owner,IDIOM_LISTENER_TYPE,&loan)!=IDIOM_RABI_OK)return EBUSY;
    *r=(struct idiom_accept_request){.loan=loan,.active=1,.fd=-1,.status=EINPROGRESS};
    return 0;
}
static void idiom_accept_step(void *payload,void *context){
    struct idiom_accept_request *r=context;
    int fd=((struct idiom_tcp_payload *)payload)->fd;
    r->fd=accept(fd,NULL,NULL);
    if(r->fd>=0){
        r->status=fcntl(r->fd,F_SETFD,FD_CLOEXEC)<0?errno:0;
    }else if(errno!=EAGAIN&&errno!=EWOULDBLOCK&&errno!=EINTR)r->status=errno;
}
static inline int idiom_accept_finish(struct idiom_accept_request *r,int status){
    if(idiom_rabi_end_loan(r->loan,IDIOM_LISTENER_TYPE)!=IDIOM_RABI_OK)status=EBUSY;
    if(status&&r->fd>=0){close(r->fd);r->fd=-1;}
    r->active=0;
    return status;
}
static inline int idiom_accept_cancel(struct idiom_accept_request *r){
    if(!r||!r->active)return EINVAL;
    return idiom_accept_finish(r,ECANCELED);
}
static inline int idiom_accept_poll(struct idiom_accept_request *r,int *out){
    if(!r||!r->active||!out||*out!=-1)return EINVAL;
    if(idiom_rabi_visit_exclusive(r->loan,IDIOM_LISTENER_TYPE,idiom_accept_step,r)!=IDIOM_RABI_OK)
        return idiom_accept_finish(r,EBUSY);
    if(r->status==EINPROGRESS)return EINPROGRESS;
    int status=idiom_accept_finish(r,r->status);
    if(!status){*out=r->fd;r->fd=-1;}
    return status;
}
static void r61_visit_listener(void *payload,void *context){
    int fd=((struct idiom_tcp_payload *)payload)->fd;
    int *port=context;
    union {struct sockaddr sa; struct sockaddr_in v4; struct sockaddr_in6 v6;} address;
    socklen_t size=sizeof address;
    if(!getsockname(fd,&address.sa,&size)){
        if(address.sa.sa_family==AF_INET6)*port=ntohs(address.v6.sin6_port);
        if(address.sa.sa_family==AF_INET)*port=ntohs(address.v4.sin_port);
    }
}
static int r61_listener(idiom_rabi_owner owner,bool accept_client){
    int value=-1;
    if(accept_client){
        struct idiom_accept_request request={0};
        struct timespec start,now;
        if(clock_gettime(CLOCK_MONOTONIC,&start)||idiom_accept_begin(&request,owner))r60_socket_error();
        int status;
        while((status=idiom_accept_poll(&request,&value))==EINPROGRESS){
            if(clock_gettime(CLOCK_MONOTONIC,&now)||
               (now.tv_sec-start.tv_sec)*1000000000LL+now.tv_nsec-start.tv_nsec>=3000000000LL){
                idiom_accept_cancel(&request);r60_socket_error();
            }
            nanosleep(&(struct timespec){.tv_nsec=1000000},NULL);
        }
        if(status)r60_socket_error();
        return value;
    }
    idiom_rabi_loan loan;
    if(idiom_rabi_borrow_exclusive(owner,IDIOM_LISTENER_TYPE,&loan)!=IDIOM_RABI_OK)r60_socket_error();
    idiom_rabi_status s=idiom_rabi_visit_exclusive(loan,IDIOM_LISTENER_TYPE,r61_visit_listener,&value);
    if(idiom_rabi_end_loan(loan,IDIOM_LISTENER_TYPE)!=IDIOM_RABI_OK||s!=IDIOM_RABI_OK||value<0)
        r60_socket_error();
    return value;
}
#endif
