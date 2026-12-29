/* Build independently of the provider that owns the runtime context. */
#include "idiom_resource_abi.h"
idiom_rabi_status publish86(const idiom_rabi_owner *values,idiom_rabi_owner *const *targets,const idiom_rabi_type *families,size_t n){
    return idiom_rabi_replace_group(values,targets,families,n);
}
