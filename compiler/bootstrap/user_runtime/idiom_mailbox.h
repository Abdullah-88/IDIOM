#ifndef IDIOM_MAILBOX_H
#define IDIOM_MAILBOX_H
/* Capacity-one move channel. Descriptors and mailbox outlive all workers.
 * Each payload is a uniquely owned heap object independent of thread-local GC.
 * Only destroy after joining producers and consumers. */
#include <errno.h>
#include <pthread.h>
#include <stddef.h>
struct idiom_payload_type { void (*drop)(void *); };
struct idiom_message {const struct idiom_payload_type *type; void *data;};
struct idiom_mailbox {
    pthread_mutex_t mutex;
    const struct idiom_payload_type *type;
    void *pending;
    int closed;
};
static inline int idiom_mailbox_init(struct idiom_mailbox *m,const struct idiom_payload_type *type){
    if(!m||!type||!type->drop)return EINVAL;
    m->pending=NULL;m->closed=0;m->type=type;
    pthread_mutexattr_t attr;
    int err=pthread_mutexattr_init(&attr);
    if(err)return err;
    err=pthread_mutexattr_settype(&attr,PTHREAD_MUTEX_ERRORCHECK);
    if(!err)err=pthread_mutex_init(&m->mutex,&attr);
    pthread_mutexattr_destroy(&attr);
    return err;
}
static inline int idiom_mailbox_send(struct idiom_mailbox *m,struct idiom_message *src){
    if(!m||!src||!src->data||src->type!=m->type)return EINVAL;
    int err=pthread_mutex_lock(&m->mutex);
    if(err)return err;
    if(m->closed)err=ECANCELED;
    else if(m->pending)err=EAGAIN;
    else {m->pending=src->data;src->data=NULL;}
    pthread_mutex_unlock(&m->mutex);
    return err;
}
static inline int idiom_mailbox_receive(struct idiom_mailbox *m,struct idiom_message *dst){
    if(!m||!dst||dst->data||dst->type!=m->type)return EINVAL;
    int err=pthread_mutex_lock(&m->mutex);
    if(err)return err;
    if(m->closed)err=ECANCELED;
    else if(!m->pending)err=EAGAIN;
    else {dst->data=m->pending;m->pending=NULL;}
    pthread_mutex_unlock(&m->mutex);
    return err;
}
static inline int idiom_mailbox_cancel(struct idiom_mailbox *m){
    if(!m)return EINVAL;
    int err=pthread_mutex_lock(&m->mutex);
    if(err)return err;
    void *orphan=m->pending;
    m->closed=1;m->pending=NULL;
    pthread_mutex_unlock(&m->mutex);
    /* Destructors may reenter a closed mailbox. */
    if(orphan)m->type->drop(orphan);
    return 0;
}
static inline int idiom_mailbox_destroy(struct idiom_mailbox *m){
    int err=idiom_mailbox_cancel(m);
    return err?err:pthread_mutex_destroy(&m->mutex);
}
#endif
