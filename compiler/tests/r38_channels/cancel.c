#include "blocking_int_channel.h"
#include <assert.h>
#include <stdio.h>
#include <sched.h>
struct worker {struct e6c_channel *channel;struct e6c_cancel_token *token;enum e6c_channel_status status;int64_t value;bool send;};
static void *work(void *arg){struct worker *w=arg;w->status=w->send?e6c_send_cancellable(w->channel,w->value,w->token):e6c_receive_cancellable(w->channel,&w->value,w->token);return NULL;}
static void wait_for(struct e6c_channel *c,bool send,size_t n){for(;;){e6c_check(pthread_mutex_lock(&c->lock));size_t k=send?c->waiting_writers:c->waiting_readers;e6c_check(pthread_mutex_unlock(&c->lock));if(k==n)return;sched_yield();}}
static void pair(bool send){
    struct e6c_channel c;struct e6c_cancel_token t;pthread_t a,b;assert(e6c_channel_init(&c,1));assert(e6c_cancel_token_init(&t));
    if(send)assert(e6c_send(&c,17)==E6C_OK);
    struct worker cancelled={&c,&t,E6C_BUSY,23,send},peer={&c,NULL,E6C_BUSY,37,send};
    assert(!pthread_create(&a,NULL,work,&cancelled));assert(!pthread_create(&b,NULL,work,&peer));wait_for(&c,send,2);
    int64_t x=999;
    assert(e6c_send_cancellable(&c,100,&t)==E6C_BUSY);
    e6c_cancel_request(&t);e6c_cancel_request(&t);assert(!pthread_join(a,NULL));assert(cancelled.status==E6C_CANCELLED&&cancelled.value==23);
    assert(e6c_receive_cancellable(&c,&x,&t)==E6C_CANCELLED&&x==999);
    if(send){assert(e6c_receive(&c,&x)==E6C_OK&&x==17);assert(!pthread_join(b,NULL));assert(peer.status==E6C_OK);assert(e6c_receive(&c,&x)==E6C_OK&&x==37);}
    else{assert(e6c_send(&c,45)==E6C_OK);assert(!pthread_join(b,NULL));assert(peer.status==E6C_OK&&peer.value==45);}
    e6c_close(&c);assert(e6c_receive(&c,&x)==E6C_CLOSED);e6c_cancel_token_destroy(&t);e6c_channel_destroy(&c);
}
static void pre_cancel(void){struct e6c_channel c;struct e6c_cancel_token t;assert(e6c_channel_init(&c,2));assert(e6c_cancel_token_init(&t));e6c_cancel_request(&t);int64_t x=9;assert(e6c_send_cancellable(&c,4,&t)==E6C_CANCELLED);assert(e6c_receive_cancellable(&c,&x,&t)==E6C_CANCELLED&&x==9);assert(e6c_send(&c,4)==E6C_OK);e6c_close(&c);assert(e6c_receive_cancellable(&c,&x,&t)==E6C_CANCELLED&&x==9);assert(e6c_receive(&c,&x)==E6C_OK&&x==4);e6c_cancel_token_destroy(&t);e6c_channel_destroy(&c);}
int main(void){pre_cancel();puts("PASS pre-cancel, sticky cancellation, graceful close drain");for(int i=0;i<100;i++){pair(false);pair(true);}puts("PASS 200 cancelled blocking operations, peer progress, no lost/inserted values");return 0;}
