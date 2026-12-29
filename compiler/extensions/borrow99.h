#ifndef IDIOM_BORROW99_H
#define IDIOM_BORROW99_H
#include "idiom_resource_abi.h"
/* Cross-object exclusive loan. Origins are alternatives in the current
   frame. The caller passes a zero-initialized result and must end it once. */
struct choice99 { idiom_rabi_type type; size_t origin; idiom_rabi_loan loan; };
idiom_rabi_status choose99(const idiom_rabi_arg *,size_t,size_t,struct choice99 *);
#endif
