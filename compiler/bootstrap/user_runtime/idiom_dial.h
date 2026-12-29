#ifndef IDIOM_DIAL_H
#define IDIOM_DIAL_H
/* Single-owner POSIX nonblocking DNS + TCP dial. Zero initialize before use.
   The successful poll transfers one nonblocking fd to the caller. */
#include "idiom_dns_async.h"
#include <unistd.h>
#include <fcntl.h>
#include <poll.h>
#include <sys/socket.h>
struct idiom_dial {
    struct idiom_dns_request *dns;
    struct addrinfo *addresses,*next;
    int active,fd,resolver_error,last_error;
};
static inline int idiom_dial_finish(struct idiom_dial *d,int status){
    if(d->dns)idiom_dns_cancel(&d->dns);
    if(d->addresses)freeaddrinfo(d->addresses);
    if(d->fd>=0)close(d->fd);
    d->fd=-1;d->active=0;d->addresses=d->next=NULL;
    return status;
}
static inline int idiom_dial_begin(struct idiom_dial *d,const char *host,const char *service){
    if(!d||d->active)return EINVAL;
    *d=(struct idiom_dial){.fd=-1,.last_error=EHOSTUNREACH};
    int rc=idiom_dns_begin(&d->dns,host,service);
    d->active=!rc;
    return rc;
}
static inline int idiom_dial_cancel(struct idiom_dial *d){
    return d&&d->active?idiom_dial_finish(d,ECANCELED):EINVAL;
}
static inline int idiom_dial_poll(struct idiom_dial *d,int *out){
    if(!d||!d->active||!out||*out!=-1)return EINVAL;
    if(d->dns){
        int rc=idiom_dns_poll(&d->dns,&d->addresses,&d->resolver_error);
        if(rc)return rc;
        if(d->resolver_error)return idiom_dial_finish(d,EHOSTUNREACH);
        d->next=d->addresses;
    }
    int err=0;
    if(d->fd>=0){
        struct pollfd event={.fd=d->fd,.events=POLLOUT};
        int n=poll(&event,1,0);
        if(!n||(n<0&&errno==EINTR))return EINPROGRESS;
        socklen_t length=sizeof err;
        if(n<0||getsockopt(d->fd,SOL_SOCKET,SO_ERROR,&err,&length)<0)err=errno;
    }else{
        struct addrinfo *a=d->next;
        if(!a)return idiom_dial_finish(d,d->last_error);
        d->next=a->ai_next;
        d->fd=socket(a->ai_family,SOCK_STREAM|SOCK_NONBLOCK|SOCK_CLOEXEC,a->ai_protocol);
        if(d->fd<0)err=errno;
        else if(connect(d->fd,a->ai_addr,a->ai_addrlen)<0){
            if(errno==EINPROGRESS||errno==EINTR)return EINPROGRESS;
            err=errno;
        }
    }
    if(err){
        if(d->fd>=0)close(d->fd);
        d->fd=-1;d->last_error=err;
        return d->next?EINPROGRESS:idiom_dial_finish(d,err);
    }
    *out=d->fd;d->fd=-1;
    return idiom_dial_finish(d,0);
}
#endif
