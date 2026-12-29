#include "task_scope.h"
#include <assert.h>
#include <stdio.h>
#include <sched.h>
struct worker {struct e6c_scope *s;struct e6c_channel *c;enum e6c_channel_status status;int64_t value;};
static void *read_one(void *p){struct worker *w=p;w->status=e6c_receive(w->c,&w->value);return NULL;}
static void *write_one(void *p){struct worker *w=p;w->status=e6c_send(w->c,w->value);return NULL;}
static void *cancel_self(void *p){struct worker *w=p;e6c_scope_cancel(w->s);return NULL;}
static void wait_blocked(struct e6c_channel *c,bool write,size_t count){for(;;){e6c_check(pthread_mutex_lock(&c->lock));size_t n=write?c->waiting_writers:c->waiting_readers;e6c_check(pthread_mutex_unlock(&c->lock));if(n==count)return;sched_yield();}}
static void cancel_test(bool from_worker){struct e6c_scope s;struct e6c_channel a,b;struct worker w[9]={0};assert(e6c_scope_init(&s));assert(e6c_channel_init(&a,1));assert(e6c_channel_init(&b,1));assert(e6c_scope_register(&s,&a));assert(e6c_scope_register(&s,&b));assert(!e6c_scope_register(&s,&a));assert(e6c_send(&b,42)==E6C_OK);
for(int i=0;i<8;i++){w[i].s=&s;w[i].c=i<4?&a:&b;w[i].value=99;assert(e6c_scope_spawn(&s,i<4?read_one:write_one,&w[i]));}
wait_blocked(&a,false,4);wait_blocked(&b,true,4);assert(!e6c_scope_cancelled(&s));assert(!e6c_scope_register(&s,&a));
if(from_worker){w[8].s=&s;assert(e6c_scope_spawn(&s,cancel_self,&w[8]));}else e6c_scope_cancel(&s);
e6c_scope_join(&s);e6c_scope_join(&s);assert(e6c_scope_cancelled(&s));assert(!e6c_scope_spawn(&s,read_one,&w[0]));for(int i=0;i<8;i++)assert(w[i].status==E6C_CLOSED);int64_t n;assert(e6c_receive(&b,&n)==E6C_OK&&n==42);assert(e6c_receive(&b,&n)==E6C_CLOSED);e6c_scope_destroy(&s);e6c_channel_destroy(&a);e6c_channel_destroy(&b);}
int main(void){for(int i=0;i<20;i++)cancel_test(i%2);puts("PASS 20 scopes, 160 blocked operations, owner/worker cancellation");struct e6c_scope s;struct e6c_channel c;struct worker w={0};assert(e6c_scope_init(&s));assert(e6c_channel_init(&c,1));assert(e6c_scope_register(&s,&c));w.s=&s;w.c=&c;w.value=123;assert(e6c_scope_spawn(&s,write_one,&w));e6c_scope_join(&s);assert(!e6c_scope_cancelled(&s));int64_t v;assert(e6c_receive(&c,&v)==E6C_OK&&v==123);e6c_close(&c);e6c_scope_destroy(&s);e6c_channel_destroy(&c);puts("PASS normal join and by-value integer transfer");return 0;}
