/* Host-only channel qualification; no claim of native IDIOM channel admission. */
#define _POSIX_C_SOURCE 200809L
#include "blocking_int_channel.h"
#include <assert.h>
#include <stdio.h>
#include <sched.h>
struct operation {struct e6c_channel *c;struct e6c_cancel_token *t;bool writer;enum e6c_channel_status status;int64_t v;};
static void *operate(void *arg){struct operation *w=arg;w->status=w->writer?e6c_send_cancellable(w->c,w->v,w->t):e6c_receive_cancellable(w->c,&w->v,w->t);return NULL;}
static void *cancel(void *arg){e6c_cancel_request(arg);return NULL;}
static void *close_channel(void *arg){e6c_close(arg);return NULL;}
static void wait_blocked(struct e6c_channel *c,bool writer){for(;;){e6c_check(pthread_mutex_lock(&c->lock));size_t n=writer?c->waiting_writers:c->waiting_readers;e6c_check(pthread_mutex_unlock(&c->lock));if(n==1)return;sched_yield();}}
static void race(bool writer){struct e6c_channel c;struct e6c_cancel_token t;pthread_t a,b,d;int64_t value=-99;assert(e6c_channel_init(&c,1));assert(e6c_cancel_token_init(&t));if(writer)assert(e6c_send(&c,17)==E6C_OK);struct operation w={&c,&t,writer,E6C_BUSY,23};assert(!pthread_create(&a,NULL,operate,&w));wait_blocked(&c,writer);assert(!pthread_create(&b,NULL,cancel,&t));assert(!pthread_create(&d,NULL,close_channel,&c));assert(!pthread_join(b,NULL));assert(!pthread_join(d,NULL));assert(!pthread_join(a,NULL));assert(w.status==E6C_CANCELLED||w.status==E6C_CLOSED);assert(w.v==23);if(writer)assert(e6c_receive(&c,&value)==E6C_OK&&value==17);value=-99;assert(e6c_receive(&c,&value)==E6C_CLOSED&&value==-99);assert(e6c_send(&c,100)==E6C_CLOSED);assert(e6c_send_cancellable(&c,100,&t)==E6C_CANCELLED);e6c_cancel_token_destroy(&t);e6c_channel_destroy(&c);}
int main(void){for(int i=0;i<200;i++){race(false);race(true);}puts("PASS 400 concurrent close/cancel races; preserved queue and output values");return 0;}
