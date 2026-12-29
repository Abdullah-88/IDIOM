#define _GNU_SOURCE
#include "../../extensions/graph99.h"
#include "../../extensions/events96.h"
#include "../../extensions/tree99.h"
#include <assert.h>
struct work {struct queue96 *q;bool done,fail;struct work *prev;};
static bool produce(void *ctx,struct e6c_cancel_token *token){
    struct work *w=ctx;
    if(w->prev)assert(w->prev->done);
    if(w->fail||e6c_cancelled(token))return false;
    struct tree89 *tree=calloc(1,sizeof *tree);
    struct node89 *root=push89(tree,NULL,calloc(1,16),free);
    assert(root&&push89(tree,root,calloc(1,128),free));
    struct message90 msg={99,tree,destroy89};
    assert(publish96(w->q,&msg,1)==DELIVERED90&&!msg.payload);
    w->done=true;
    return true;
}
int main(void){
    struct queue96 q;
    assert(open96(&q,99));
    enum { N=259 };
    struct task99 t[N];
    struct work w[N];
    size_t deps[N];
    for(size_t i=0;i<N;i++){
        deps[i]=i;
        w[i]=(struct work){&q,false,false,i&&i<N-1?w:NULL};
        t[i]=(struct task99){produce,w+i,i?1:0,deps};
    }
    t[N-1].count=N-2;t[N-1].before=deps+1;
    t[N-2].before=deps+N-1;
    assert(!graph99(t,N,16)&&!q.used);
    t[N-2].before=deps;
    deps[2]=1;assert(!graph99(t,N,16)&&!q.used);deps[2]=2;
    deps[2]=N;assert(!graph99(t,N,16)&&!q.used);deps[2]=2;
    w[0].fail=true;assert(!graph99(t,N,16)&&!q.used);w[0].fail=false;
    assert(graph99(t,N,16)&&q.used==N);
    for(size_t i=0;i<N;i++)assert(w[i].done);
    destroy96(&q);
}
