#include "idiom_borrow_batch.h"
/* Instrumented loan provider for the portable runtime component. */
static volatile unsigned acquired,ended,visits,fail_at;
idiom_rabi_status idiom_rabi_reborrow_exclusive(idiom_rabi_loan parent,idiom_rabi_type t,idiom_rabi_loan *out){
    if(t!=91||parent.owner.slot!=acquired)return IDIOM_RABI_INVALID;
    if(acquired==fail_at)return IDIOM_RABI_BUSY;
    out->owner.slot=acquired++;
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_end_loan(idiom_rabi_loan loan,idiom_rabi_type t){
    if(t!=91||loan.owner.slot!=acquired-ended-1)return IDIOM_RABI_INVALID;
    ended++;
    return IDIOM_RABI_OK;
}
static idiom_rabi_status visit(const idiom_rabi_loan *loans,size_t n,void *context){
    for(size_t i=0;i<n;i++)if(loans[i].owner.slot!=i)return IDIOM_RABI_INVALID;
    visits++;
    return context?IDIOM_RABI_BUSY:IDIOM_RABI_OK;
}
__attribute__((export_name("trial")))
int trial(unsigned n,unsigned limit,int reject){
    idiom_borrow_arg args[64];
    if(n>64)return 0;
    acquired=ended=visits=0;fail_at=limit;
    for(unsigned i=0;i<n;i++){
        args[i].parent=(idiom_rabi_loan){0};
        args[i].parent.owner.slot=i;args[i].type=91;
    }
    idiom_rabi_status actual=idiom_borrow_call(args,n,visit,reject?args:NULL);
    idiom_rabi_status expected=!n?IDIOM_RABI_INVALID:reject||limit<n?IDIOM_RABI_BUSY:IDIOM_RABI_OK;
    return actual==expected&&acquired==(n<limit?n:limit)&&ended==acquired&&visits==(n&&limit>=n);
}
