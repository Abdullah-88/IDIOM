#ifndef IDIOM_LEASES96_H
#define IDIOM_LEASES96_H
#include <pthread.h>
#include <stdint.h>
#include <stdlib.h>
#include <stdbool.h>
#include <errno.h>
/* Index-based nonblocking read/write leases. Each lease has a stable address
   until release. Resizing moves counters only. Never move a live bank. */
struct slot96 {size_t readers;bool exclusive;};
struct request96 {size_t index;bool shared;};
struct lease96 {
    struct lease96 *next;
    pthread_t owner;
    size_t count;
    struct request96 requests[];
};
struct bank96 {
    pthread_mutex_t gate;
    size_t length;
    struct slot96 *slots;
    struct lease96 *active;
};
static int init_bank96(struct bank96 *b){
    *b=(struct bank96){0};
    return pthread_mutex_init(&b->gate,NULL);
}
static int resize_bank96(struct bank96 *b,size_t length){
    if(length>SIZE_MAX/sizeof *b->slots)return EOVERFLOW;
    pthread_mutex_lock(&b->gate);
    int rc=0;
    for(size_t i=length;i<b->length;i++)
        if(b->slots[i].exclusive||b->slots[i].readers){rc=EBUSY;goto done;}
    struct slot96 *slots=length?calloc(length,sizeof *slots):NULL;
    if(length&&!slots){rc=ENOMEM;goto done;}
    for(size_t i=0;i<length&&i<b->length;i++)slots[i]=b->slots[i];
    free(b->slots);b->slots=slots;b->length=length;
done:
    pthread_mutex_unlock(&b->gate);
    return rc;
}
static int order96(const void *a,const void *b){
    size_t x=((const struct request96*)a)->index,y=((const struct request96*)b)->index;
    return (x>y)-(x<y);
}
static int claim96(struct bank96 *b,const struct request96 *r,size_t n,struct lease96 **out){
    if(!r||!n||!out||*out)return EINVAL;
    if(n>(SIZE_MAX-sizeof(struct lease96))/sizeof *r)return EOVERFLOW;
    struct lease96 *l=malloc(sizeof *l+n*sizeof *r);
    if(!l)return ENOMEM;
    l->owner=pthread_self();l->count=n;
    for(size_t i=0;i<n;i++)l->requests[i]=r[i];
    qsort(l->requests,n,sizeof *r,order96);
    pthread_mutex_lock(&b->gate);
    int rc=0;
    for(size_t i=0;i<n;i++){
        size_t k=l->requests[i].index;
        if(k>=b->length){rc=ERANGE;goto done;}
        if(i&&k==l->requests[i-1].index){rc=EINVAL;goto done;}
        struct slot96 s=b->slots[k];
        if(s.exclusive||(!l->requests[i].shared&&s.readers)||s.readers==SIZE_MAX){rc=EBUSY;goto done;}
    }
    for(size_t i=0;i<n;i++){
        struct slot96 *s=b->slots+l->requests[i].index;
        if(l->requests[i].shared)s->readers++;
        else s->exclusive=true;
    }
    l->next=b->active;b->active=l;*out=l;
done:
    pthread_mutex_unlock(&b->gate);
    if(rc)free(l);
    return rc;
}
static int release96(struct bank96 *b,struct lease96 **handle){
    if(!handle||!*handle)return EINVAL;
    pthread_mutex_lock(&b->gate);
    struct lease96 **at=&b->active;
    while(*at&&*at!=*handle)at=&(*at)->next;
    struct lease96 *l=*at;
    if(!l||!pthread_equal(l->owner,pthread_self())){
        pthread_mutex_unlock(&b->gate);return EPERM;
    }
    for(size_t i=0;i<l->count;i++){
        struct slot96 *s=b->slots+l->requests[i].index;
        if(l->requests[i].shared)s->readers--;
        else s->exclusive=false;
    }
    *at=l->next;*handle=NULL;
    pthread_mutex_unlock(&b->gate);free(l);return 0;
}
/* Join all workers before final destruction. */
static int destroy_bank96(struct bank96 *b){
    int rc=resize_bank96(b,0);
    return rc?rc:pthread_mutex_destroy(&b->gate);
}
#endif
