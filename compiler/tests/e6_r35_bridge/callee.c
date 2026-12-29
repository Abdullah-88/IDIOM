#include "idiom_resource_abi.h"
#include <assert.h>
/* Separately compiled C callee, a reference lowering witness only. */
idiom_rabi_status consume_file(uint64_t ticket,uint64_t site,int fail,int64_t *value) {
    idiom_rabi_owner local;
    idiom_rabi_status rc=idiom_rabi_enter_planned_file(ticket,site,&local);
    if(rc!=IDIOM_RABI_OK) return rc;
    assert(idiom_rabi_file_read_byte(local,value)==IDIOM_RABI_OK);
    if(fail) idiom_rabi_raise("FileResourceFailure","after commit");
    return idiom_rabi_finish(local.frame);
}
