#ifndef IDIOM_LOCKS102_H
#define IDIOM_LOCKS102_H
#include "leases96.h"
/* Select the first available complete request set in rotating order.
   All sets must be valid. Candidate storage stays immutable for this call.
   The bank lock serializes selection with resize and release. */
struct alternative102 { const struct request96 *requests; size_t count; };
static int choose_locks102(struct bank96 *b,const struct alternative102 *sets,size_t n,
        size_t *cursor,size_t *selected,struct lease96 **out){
    if(!b||!sets||!n||!cursor||!selected||selected==cursor||!out||*out)return EINVAL;
    size_t largest=0;
    for(size_t i=0;i<n;i++){
        if(!sets[i].requests||!sets[i].count)return EINVAL;
        if(sets[i].count>largest)largest=sets[i].count;
    }
    if(largest>(SIZE_MAX-sizeof(struct lease96))/sizeof(struct request96))return EOVERFLOW;
    struct lease96 *l=malloc(sizeof *l+largest*sizeof(struct request96));
    if(!l)return ENOMEM;
    int rc=EBUSY;
    size_t pick=n;
    pthread_mutex_lock(&b->gate);
    size_t i=*cursor%n;
    for(size_t j=0;j<n;j++,i=(i+1)%n){
        bool available=true;
        for(size_t k=0;k<sets[i].count;k++){
            struct request96 r=sets[i].requests[k];
            if(r.index>=b->length){rc=ERANGE;goto done;}
            for(size_t h=0;h<k;h++)if(sets[i].requests[h].index==r.index){rc=EINVAL;goto done;}
            struct slot96 s=b->slots[r.index];
            if(s.exclusive||(!r.shared&&s.readers)||s.readers==SIZE_MAX)available=false;
        }
        if(available&&pick==n)pick=i;
    }
    if(pick==n)goto done;
    l->count=sets[pick].count;l->owner=pthread_self();
    for(size_t k=0;k<l->count;k++){
        struct request96 r=l->requests[k]=sets[pick].requests[k];
        if(r.shared)b->slots[r.index].readers++;
        else b->slots[r.index].exclusive=true;
    }
    l->next=b->active;b->active=l;
    *out=l;*selected=pick;*cursor=(pick+1)%n;rc=0;
done:
    pthread_mutex_unlock(&b->gate);
    if(rc)free(l);
    return rc;
}
#endif
