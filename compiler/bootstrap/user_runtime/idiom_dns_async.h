#ifndef IDIOM_DNS_ASYNC_H
#define IDIOM_DNS_ASYNC_H
/* POSIX host API. Define _POSIX_C_SOURCE >= 200112L before system headers.
 * One caller owns the request. A detached resolver owns a second reference.
 * Cancellation releases the caller immediately, without cancelling libc. */
#include <pthread.h>
#include <netdb.h>
#include <stdlib.h>
#include <string.h>
#include <errno.h>
#include <unistd.h>
#include <fcntl.h>
struct idiom_dns_request {
    int event[2];
    pthread_mutex_t lock;
    int complete,abandoned,result;
    struct addrinfo *addresses;
    char host[254],port[6];
};
static inline void idiom_dns_destroy(struct idiom_dns_request *r){
    if(r->addresses)freeaddrinfo(r->addresses);
    close(r->event[0]);if(r->event[1]>=0)close(r->event[1]);
    pthread_mutex_destroy(&r->lock);
    free(r);
}
static inline void *idiom_dns_worker(void *ptr){
    struct idiom_dns_request *r=ptr;
    struct addrinfo hints={.ai_family=AF_UNSPEC,.ai_socktype=SOCK_STREAM,.ai_flags=AI_NUMERICSERV};
    struct addrinfo *list=NULL;
    int result=getaddrinfo(r->host,r->port,&hints,&list);
    pthread_mutex_lock(&r->lock);
    r->result=result;r->addresses=result?NULL:list;r->complete=1;
    /* Closing the only writer wakes poll without risking SIGPIPE. */
    close(r->event[1]);r->event[1]=-1;
    int abandoned=r->abandoned;
    pthread_mutex_unlock(&r->lock);
    if(abandoned)idiom_dns_destroy(r);
    return NULL;
}
static inline int idiom_dns_begin(struct idiom_dns_request **out,const char *host,const char *port){
    if(!out||*out||!host||!*host||strlen(host)>253||!port||!*port||strlen(port)>5||
       strspn(port,"0123456789")!=strlen(port)||atoi(port)<1||atoi(port)>65535)return EINVAL;
    struct idiom_dns_request *r=calloc(1,sizeof *r);
    if(!r)return ENOMEM;
    strcpy(r->host,host);strcpy(r->port,port);
    int err=pthread_mutex_init(&r->lock,NULL);
    if(err){free(r);return err;}
    if(pipe(r->event)){err=errno;pthread_mutex_destroy(&r->lock);free(r);return err;}
    if(fcntl(r->event[0],F_SETFD,FD_CLOEXEC)||fcntl(r->event[1],F_SETFD,FD_CLOEXEC)){
        err=errno;idiom_dns_destroy(r);return err;
    }
    pthread_attr_t attr;
    err=pthread_attr_init(&attr);
    if(!err){
        pthread_t thread;
        err=pthread_attr_setdetachstate(&attr,PTHREAD_CREATE_DETACHED);
        if(!err)err=pthread_create(&thread,&attr,idiom_dns_worker,r);
        pthread_attr_destroy(&attr);
    }
    if(err){idiom_dns_destroy(r);return err;}
    *out=r;return 0;
}
/* Returns EINPROGRESS or zero. The caller owns successful results and must
 * release them with freeaddrinfo. Resolver errors are returned via result. */
static inline int idiom_dns_poll(struct idiom_dns_request **request,struct addrinfo **out,int *result){
    if(!request||!*request||!out||*out||!result)return EINVAL;
    struct idiom_dns_request *r=*request;
    pthread_mutex_lock(&r->lock);
    if(!r->complete){pthread_mutex_unlock(&r->lock);return EINPROGRESS;}
    *result=r->result;*out=r->addresses;r->addresses=NULL;
    pthread_mutex_unlock(&r->lock);
    *request=NULL;idiom_dns_destroy(r);return 0;
}
static inline void idiom_dns_cancel(struct idiom_dns_request **request){
    if(!request||!*request)return;
    struct idiom_dns_request *r=*request;*request=NULL;
    pthread_mutex_lock(&r->lock);
    r->abandoned=1;
    int done=r->complete;
    pthread_mutex_unlock(&r->lock);
    if(done)idiom_dns_destroy(r);
}
#endif
