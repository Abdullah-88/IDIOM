#include "blocking_int_channel.h"
#include <assert.h>
#include <stdio.h>
#include <sched.h>
#define N 4
#define ITEMS 2000
struct worker {struct e6c_channel *c; int base; int64_t value; enum e6c_channel_status status; unsigned seen[N*ITEMS];};
static void *one_send(void *p){struct worker *w=p;w->status=e6c_send(w->c,w->value);return NULL;}
static void *one_receive(void *p){struct worker *w=p;w->status=e6c_receive(w->c,&w->value);return NULL;}
static void *producer(void *p){struct worker *w=p;for(int i=0;i<ITEMS;i++)assert(e6c_send(w->c,w->base+i)==E6C_OK);return NULL;}
static void *consumer(void *p){struct worker *w=p;int64_t v;while(e6c_receive(w->c,&v)==E6C_OK){assert(v>=0&&v<N*ITEMS);++w->seen[v];}return NULL;}
static void wait_blocked(struct e6c_channel *c,bool writers){for(;;){e6c_check(pthread_mutex_lock(&c->lock));size_t n=writers?c->waiting_writers:c->waiting_readers;e6c_check(pthread_mutex_unlock(&c->lock));if(n==N)return;sched_yield();}}
static void close_test(bool writers){struct e6c_channel c;pthread_t t[N];struct worker w[N]={0};assert(e6c_channel_init(&c,1));if(writers)assert(e6c_send(&c,123)==E6C_OK);for(int i=0;i<N;i++){w[i].c=&c;w[i].value=456;assert(!pthread_create(&t[i],NULL,writers?one_send:one_receive,&w[i]));}wait_blocked(&c,writers);e6c_close(&c);e6c_close(&c);for(int i=0;i<N;i++){assert(!pthread_join(t[i],NULL));assert(w[i].status==E6C_CLOSED);}int64_t x=-1;if(writers)assert(e6c_receive(&c,&x)==E6C_OK&&x==123);assert(e6c_receive(&c,&x)==E6C_CLOSED);assert(e6c_send(&c,9)==E6C_CLOSED);e6c_channel_destroy(&c);}
static void traffic(size_t cap){struct e6c_channel c;pthread_t p[N],q[N];struct worker a[N]={0},b[N]={0};assert(e6c_channel_init(&c,cap));for(int i=0;i<N;i++){a[i].c=&c;a[i].base=i*ITEMS;b[i].c=&c;assert(!pthread_create(&p[i],NULL,producer,&a[i]));assert(!pthread_create(&q[i],NULL,consumer,&b[i]));}for(int i=0;i<N;i++)assert(!pthread_join(p[i],NULL));e6c_close(&c);for(int i=0;i<N;i++)assert(!pthread_join(q[i],NULL));for(int j=0;j<N*ITEMS;j++){unsigned sum=0;for(int i=0;i<N;i++)sum+=b[i].seen[j];assert(sum==1);}e6c_channel_destroy(&c);}
int main(void){struct e6c_channel c;assert(!e6c_channel_init(&c,0));assert(!e6c_channel_init(&c,65537));assert(e6c_channel_init(&c,4));for(int i=0;i<4;i++)assert(e6c_send(&c,i)==E6C_OK);e6c_close(&c);for(int i=0;i<4;i++){int64_t v=-1;assert(e6c_receive(&c,&v)==E6C_OK&&v==i);}e6c_channel_destroy(&c);puts("PASS FIFO close and drain, capacity limits");for(int i=0;i<10;i++){close_test(false);close_test(true);}puts("PASS blocked reader/writer close wakeups x20");traffic(1);traffic(7);traffic(64);puts("PASS 24000 values, four producers and four consumers");return 0;}
