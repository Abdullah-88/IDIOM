#include "borrow99.h"
idiom_rabi_status choose99(const idiom_rabi_arg *args,size_t count,size_t selected,struct choice99 *out){
    if(!args||selected>=count||!out||out->type)return IDIOM_RABI_INVALID;
    for(size_t i=0;i<count;i++){
        idiom_rabi_owner old=args[i].owner,current;
        idiom_rabi_status rc=idiom_rabi_get(old.frame,old.slot,args[i].type,&current);
        if(rc)return rc;
        if(current.ticket!=old.ticket||current.generation!=old.generation)return IDIOM_RABI_INVALID;
    }
    struct choice99 result={.type=args[selected].type,.origin=selected};
    idiom_rabi_status rc=idiom_rabi_borrow_exclusive(args[selected].owner,result.type,&result.loan);
    if(!rc)*out=result;
    return rc;
}
