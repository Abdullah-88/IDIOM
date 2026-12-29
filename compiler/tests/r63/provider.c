#include "idiom_borrow_batch.h"
static void add(void *p,void *ctx){*(int *)ctx+=*(int *)p;}
idiom_rabi_status sum_pair(const idiom_rabi_loan *loans,size_t count,void *ctx){
    if(count!=2)return IDIOM_RABI_INVALID;
    for(size_t i=0;i<count;i++){
        idiom_rabi_status s=idiom_rabi_visit_exclusive(loans[i],101+i,add,ctx);
        if(s)return s;
    }
    return IDIOM_RABI_OK;
}
