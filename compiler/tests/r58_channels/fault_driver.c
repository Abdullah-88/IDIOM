#define _POSIX_C_SOURCE 200809L
#include "idiom_stage0_runtime.h"
#include <assert.h>
#include <errno.h>
static int mode,created,joined,destroyed,sent,cancelled;
static void *r58_calloc(size_t n,size_t s){if(mode==1)return NULL;return calloc(n,s);}
#define calloc r58_calloc
#define e6c_channel_destroy underlying_destroy
#define e6c_send_cancellable underlying_send
#include "idiom_blocking_int_channel.h"
#undef calloc
#undef e6c_channel_destroy
#undef e6c_send_cancellable
static void e6c_channel_destroy(struct e6c_channel *q){assert(created==joined);++destroyed;underlying_destroy(q);}
static enum e6c_channel_status e6c_send_cancellable(struct e6c_channel *q,int64_t v,struct e6c_cancel_token *t){enum e6c_channel_status s=underlying_send(q,v,t);if(s==E6C_OK)++sent;if(s==E6C_CANCELLED)++cancelled;return s;}
static int r58_create(pthread_t *thread,const pthread_attr_t *attr,void *(*fn)(void *),void *arg){if(mode==2)return EAGAIN;int s=pthread_create(thread,attr,fn,arg);if(!s)++created;return s;}
static int r58_join(pthread_t thread,void **result){int s=pthread_join(thread,result);if(!s)++joined;return s;}
#define pthread_create r58_create
#define pthread_join r58_join
#define main channel_generated_main
#include R58_CHANNEL_EMISSION
#undef main
#undef pthread_create
#undef pthread_join
int main(int argc,char **argv){assert(argc==2);mode=atoi(argv[1]);for(int i=0;i<100;i++){created=joined=destroyed=sent=cancelled=0;int rc=channel_generated_main(argc,argv);assert(rc==(mode?1:0));if(mode==1)assert(!created&&!joined&&!destroyed&&!sent&&!cancelled);else if(mode==2)assert(!created&&!joined&&destroyed==1&&!sent&&!cancelled);else {assert(created==1&&joined==1&&destroyed==1);
#ifdef R58_CANCEL_PROFILE
assert(sent<=1&&cancelled==1);
#else
assert(sent==5&&!cancelled);
#endif
}}return 0;}
