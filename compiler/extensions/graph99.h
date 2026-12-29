#ifndef IDIOM_GRAPH99_H
#define IDIOM_GRAPH99_H
#include "idiom_task_graph.h"
#include <stdlib.h>
/* Immutable descriptors and borrowed contexts live through the last join.
   Predecessor indices are unique per node. Validate the complete topology
   before invoking any user code, including disconnected components. */
struct task99 {
    bool (*run)(void *,struct e6c_cancel_token *);
    void *context;
    size_t count;
    const size_t *before;
};
struct vertex99 { size_t degree,offset,end,seen; };
static bool graph99(const struct task99 *tasks,size_t n,size_t parallelism){
    if(!parallelism||parallelism>64||(!tasks&&n)||n>=SIZE_MAX/sizeof(struct vertex99))return false;
    if(!n)return true;
    struct vertex99 *v=calloc(n,sizeof *v);
    size_t *order=calloc(n,sizeof *order), *edges=NULL,*waves=calloc(n,sizeof *waves);
    bool ok=false;
    if(!v||!order||!waves)goto done;
    size_t total=0,head=0,tail=0,batches=0;
    for(size_t i=0;i<n;i++){
        const struct task99 *t=tasks+i;
        if(!t->run||t->count>=n||(!t->before&&t->count)||
           t->count>SIZE_MAX/sizeof(size_t)-total)goto done;
        total+=t->count;
        v[i].degree=t->count;
        if(!t->count)order[tail++]=i;
        for(size_t j=0;j<t->count;j++){
            size_t from=t->before[j];
            if(from>=n||from==i||v[from].seen==i+1)goto done;
            v[from].seen=i+1;
            v[from].end++;
        }
    }
    if(total&&!(edges=calloc(total,sizeof *edges)))goto done;
    size_t base=0;
    for(size_t i=0;i<n;i++){
        v[i].offset=base;
        base+=v[i].end;
        v[i].end=v[i].offset;
    }
    for(size_t i=0;i<n;i++)for(size_t j=0;j<tasks[i].count;j++)
        edges[v[tasks[i].before[j]].end++]=i;
    while(head<tail){
        size_t stop=tail-head>parallelism?head+parallelism:tail;
        waves[batches++]=stop;
        while(head<stop){
            struct vertex99 node=v[order[head++]];
            for(size_t j=node.offset;j<node.end;j++)
                if(!--v[edges[j]].degree)order[tail++]=edges[j];
        }
    }
    if(tail!=n)goto done;
    head=0;
    for(size_t i=0;i<batches;i++){
        struct idiom_graph_node ready[64];
        size_t count=0;
        while(head<waves[i]){
            const struct task99 *t=tasks+order[head++];
            ready[count++]=(struct idiom_graph_node){0,t->run,t->context};
        }
        if(!idiom_graph_run(ready,count))goto done;
    }
    ok=true;
done:
    free(edges);free(waves);free(order);free(v);
    return ok;
}
#endif
