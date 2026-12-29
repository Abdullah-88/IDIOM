#ifndef IDIOM_OWNED_CHANNEL90_H
#define IDIOM_OWNED_CHANNEL90_H
#include "idiom_blocking_int_channel.h"
/* Messages must own all their storage independently of the sending runtime
 * context. Disposers must be callable on the receiving thread. */
struct message90 {
    uint64_t family;
    void *payload;
    void (*dispose)(void *);
};
struct mailbox90 {struct e6c_channel queue;uint64_t family;};
enum delivery90 {DELIVERED90,CLOSED90,CANCELLED90,BUSY90,INVALID90,NOMEM90};
static enum delivery90 status90(enum e6c_channel_status status){
    switch(status){
        case E6C_OK:return DELIVERED90;
        case E6C_CLOSED:return CLOSED90;
        case E6C_CANCELLED:return CANCELLED90;
        case E6C_BUSY:return BUSY90;
    }
    return INVALID90;
}
static bool open90(struct mailbox90 *box,uint64_t family,size_t bound){
    if(!family||!e6c_channel_init(&box->queue,bound))return false;
    box->family=family;
    return true;
}
static enum delivery90 send90(struct mailbox90 *box,struct message90 *source,struct e6c_cancel_token *token){
    if(!source->payload||!source->dispose||source->family!=box->family)return INVALID90;
    struct message90 *owned=malloc(sizeof *owned);
    if(!owned)return NOMEM90;
    *owned=*source;
    *source=(struct message90){0};
    enum delivery90 status=status90(e6c_send_cancellable(&box->queue,(intptr_t)owned,token));
    if(status!=DELIVERED90){*source=*owned;free(owned);}
    return status;
}
static enum delivery90 receive90(struct mailbox90 *box,struct message90 *target,struct e6c_cancel_token *token){
    if(target->payload)return INVALID90;
    int64_t raw;
    enum delivery90 status=status90(e6c_receive_cancellable(&box->queue,&raw,token));
    if(status==DELIVERED90){
        struct message90 *owned=(struct message90 *)(intptr_t)raw;
        *target=*owned;free(owned);
    }
    return status;
}
static void drop90(struct message90 *m){
    if(m->payload){
        struct message90 value=*m;
        *m=(struct message90){0};
        value.dispose(value.payload);
    }
}
/* Close and join concurrent users before destroying. */
static void destroy_mailbox90(struct mailbox90 *box){
    struct message90 m={0};
    e6c_close(&box->queue);
    while(receive90(box,&m,NULL)==DELIVERED90)drop90(&m);
    e6c_channel_destroy(&box->queue);
}
#endif
