#ifndef IDIOM_LIFETIME100_H
#define IDIOM_LIFETIME100_H
#include "borrow99.h"
/* Lifetime table: "ILT1", arity, result width, alternatives, reserved zero,
   arity big-endian nominal IDs, then alternative-major origin ordinals.
   No native pointers or padding cross the boundary. */
size_t export100(unsigned char *dst,size_t cap,const idiom_rabi_type *types,
                 size_t arity,const unsigned char *map,size_t width,size_t alternatives);
idiom_rabi_status acquire100(const unsigned char *data,size_t size,size_t branch,
                             const idiom_rabi_arg *args,size_t count,
                             struct choice99 *out,size_t width);
#endif
