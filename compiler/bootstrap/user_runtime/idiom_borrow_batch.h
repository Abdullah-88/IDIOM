#ifndef IDIOM_BORROW_BATCH_H
#define IDIOM_BORROW_BATCH_H
#include "idiom_resource_abi.h"
/* Trusted synchronous provider ABI. A callback may visit its loan handles
 * but may not end, retain or further delegate them or perform nonlocal exits.
 * Acquisition is atomic. Writes made inside the callback are not undone. */
typedef struct {idiom_rabi_loan parent; idiom_rabi_type type;} idiom_borrow_arg;
typedef idiom_rabi_status (*idiom_borrow_provider)(const idiom_rabi_loan *,size_t,void *);
static inline idiom_rabi_status idiom_borrow_call(const idiom_borrow_arg *args,size_t count,
        idiom_borrow_provider provider,void *context){
    if(!provider||!args||!count||count>IDIOM_RABI_MAX_SLOTS)return IDIOM_RABI_INVALID;
    idiom_rabi_loan staged[IDIOM_RABI_MAX_SLOTS];
    size_t n=0;
    idiom_rabi_status status=IDIOM_RABI_OK;
    for(;n<count;n++){
        status=idiom_rabi_reborrow_exclusive(args[n].parent,args[n].type,&staged[n]);
        if(status!=IDIOM_RABI_OK)break;
    }
    if(n==count)status=provider(staged,count,context);
    while(n){
        --n;
        if(idiom_rabi_end_loan(staged[n],args[n].type)!=IDIOM_RABI_OK)
            status=IDIOM_RABI_INVALID;
    }
    return status;
}
#endif
