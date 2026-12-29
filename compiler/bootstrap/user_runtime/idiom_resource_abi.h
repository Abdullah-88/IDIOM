#ifndef IDIOM_RESOURCE_ABI_H
#define IDIOM_RESOURCE_ABI_H
/* Experimental Linux C99 ABI, v4. Managed payloads are opt-in; no source-level borrowing. */
#include <stddef.h>
#include <stdint.h>
#define IDIOM_RABI_VERSION 4u
#define IDIOM_RABI_MAX_SLOTS 64u
#define IDIOM_RABI_MAX_REBORROWS 16u
typedef uint64_t idiom_rabi_frame;
typedef uint64_t idiom_rabi_type;
typedef struct { idiom_rabi_frame frame; size_t slot; uint64_t ticket, generation; } idiom_rabi_owner;
typedef struct { idiom_rabi_owner owner; idiom_rabi_type type; } idiom_rabi_arg;
/* Reserved canonical built-in FileResource identity; generic adopt rejects it. */
#define IDIOM_RABI_FILE_TYPE UINT64_C(0x4944494f4d46494c)
typedef struct { idiom_rabi_owner owner; uint64_t lease; } idiom_rabi_loan;
typedef void (*idiom_rabi_visitor)(void *, void *);
typedef enum { IDIOM_RABI_OK=0, IDIOM_RABI_INVALID, IDIOM_RABI_NOMEM, IDIOM_RABI_BUSY } idiom_rabi_status;
typedef void (*idiom_rabi_disposer)(void *);
typedef void (*idiom_rabi_tracer)(const void *);
/* All routines are synchronous and context-local. Error returns leave ownership unchanged.
 * A successful adopt takes ownership of a non-null, uniquely owned unmanaged payload.
 * Type IDs must be nonzero canonical nominal identities assigned by the emitter. */
/* Transfer a group from a child frame. Types are explicit per pair.
 * Any failed preflight leaves both owner vectors unchanged. */
idiom_rabi_status idiom_rabi_replace_group(const idiom_rabi_owner *values,idiom_rabi_owner *const *targets,const idiom_rabi_type *families,size_t n);
idiom_rabi_status idiom_rabi_open(const idiom_rabi_type *types, size_t count, idiom_rabi_frame *out);
idiom_rabi_status idiom_rabi_enter(idiom_rabi_frame caller, const idiom_rabi_arg *args, size_t argc,
    const idiom_rabi_type *types, size_t count, idiom_rabi_frame *out);
/* Atomic preflight and entry for a result-bearing call. The destination must
 * be empty or be one of the consumed sources, of the stated nominal type.
 * Failed preflight/allocation leaves all owners and *out unchanged. A successful
 * entry binds the child frame to this exact caller result destination. */
/* Bit i borrows resource argument i until frame exit. No scalar positions
 * are counted. Result type zero indicates an action. */
idiom_rabi_status idiom_rabi_enter_modes(uint64_t views,idiom_rabi_frame caller, const idiom_rabi_arg *args, size_t argc,
    const idiom_rabi_type *types, size_t count, size_t destination, idiom_rabi_type result_type,
    idiom_rabi_frame *out);
idiom_rabi_status idiom_rabi_enter_result(idiom_rabi_frame caller, const idiom_rabi_arg *args, size_t argc,
    const idiom_rabi_type *types, size_t count, size_t destination, idiom_rabi_type result_type,
    idiom_rabi_frame *out);
/* Trusted emitter/runtime bridge, not a public IDIOM call syntax. Consume
 * the sole live FileResource acquisition in the current lexical plan.
 * Caller must supply an independently verified normal and exact exceptional
 * consumed-state exit schedule (FileResourceFailure at the current origin).
 * Validation and both allocations precede commitment; *out is untouched on
 * failure. Success leaves a lexical tombstone and owns the file in a child
 * ABI frame. No result publication back into the lexical plan is supported. */
idiom_rabi_status idiom_rabi_enter_planned_file(uint64_t ticket, uint64_t site, idiom_rabi_owner *out);
/* R39 strict staged bridge (experimental, additive v4 API). All arguments
 * must have been evaluated by the trusted caller before entry. The top lexical
 * plan must authorize a live FileResourceFailure row at precommit_origin,
 * a consumed FileResourceFailure row at postcommit_origin, and a normal
 * consumed exit. Distinct nonnegative origins are required. An enclosing
 * unchecked exact resource plan is unsupported. Error status preserves the
 * owner, output and precommit origin; successful entry updates the origin
 * to postcommit_origin before returning the newly committed callee owner.
 * Caller may raise FileResourceFailure on a precommit failure, or finish the
 * callee normally. No native IDIOM call admission is implied. */
idiom_rabi_status idiom_rabi_enter_planned_file_staged(uint64_t ticket, uint64_t site,
    int64_t precommit_origin, int64_t postcommit_origin, idiom_rabi_owner *out);
/* R56 experimental simultaneous lexical transfer. Every acquisition slot in
 * the current exact plan must be a distinct live FileResource, and the input
 * arrays are in callee parameter order (not cleanup order). Requires 2..64
 * owners, exact all-live precommit, all-consumed postcommit and normal rows.
 * All allocations precede commitment. Error leaves every owner and output
 * unchanged. Successful entry consumes every lexical token atomically; the
 * returned handles share one child frame. Trusted C bridge only. */
idiom_rabi_status idiom_rabi_enter_planned_files_staged(const uint64_t *tickets,
    const uint64_t *sites, size_t count, int64_t precommit_origin,
    int64_t postcommit_origin, idiom_rabi_owner *out);
/* Only the active ABI FileResource owner may read. I/O failures raise the
 * checked FileResourceFailure issue through the ordinary issue stack. */
/* R57 trusted result-acquisition primitive. Open a read-only file directly
 * into an empty ABI slot. Invalid input or allocation failure leaves the slot
 * and output unchanged. Open failure raises FileResourceFailure before
 * publication. The frame may publish the owner via idiom_rabi_return. */
idiom_rabi_status idiom_rabi_file_open(idiom_rabi_frame frame, size_t slot,
    const char *path, idiom_rabi_owner *out);
idiom_rabi_status idiom_rabi_file_read_byte(idiom_rabi_owner owner, int64_t *out);
/* R40 experimental explicit checked close. Invalid/stale/borrowed owners
 * return status without consuming. A valid owner is invalidated before the
 * Linux close syscall; a close error raises FileResourceFailure with the
 * slot already empty. No retry and no second descriptor disposal. */
idiom_rabi_status idiom_rabi_file_close(idiom_rabi_owner owner);
idiom_rabi_status idiom_rabi_adopt(idiom_rabi_frame frame, size_t slot, idiom_rabi_type type,
    void *payload, idiom_rabi_disposer dispose, idiom_rabi_owner *out);
/* Payload is a uniquely owned external box; tracer marks its managed fields.
 * The disposer frees the box. Both callbacks must not reenter the ABI or throw. */
idiom_rabi_status idiom_rabi_adopt_managed(idiom_rabi_frame frame, size_t slot, idiom_rabi_type type,
    void *payload, idiom_rabi_disposer dispose, idiom_rabi_tracer trace, idiom_rabi_owner *out);
idiom_rabi_status idiom_rabi_get(idiom_rabi_frame frame, size_t slot, idiom_rabi_type type, idiom_rabi_owner *out);
idiom_rabi_status idiom_rabi_release(idiom_rabi_owner owner, idiom_rabi_type type);
idiom_rabi_status idiom_rabi_finish(idiom_rabi_frame frame);
idiom_rabi_status idiom_rabi_return(idiom_rabi_owner owner, idiom_rabi_type type,
    idiom_rabi_frame caller, size_t destination, idiom_rabi_owner *out);
/* Exclusive whole-owner leases. Copies of a loan handle alias the same lease;
 * only the active leaf may be used or ended. A child suspends its parent.
 * The visitor may inspect/mutate the payload only during the callback; it
 * must not retain pointers, call the ABI, collect, or raise a checked issue.
 * These are trusted C capabilities, not IDIOM source-level loan analysis. */
idiom_rabi_status idiom_rabi_borrow_exclusive(idiom_rabi_owner owner, idiom_rabi_type type, idiom_rabi_loan *out);
idiom_rabi_status idiom_rabi_reborrow_exclusive(idiom_rabi_loan parent, idiom_rabi_type type, idiom_rabi_loan *out);
idiom_rabi_status idiom_rabi_visit_exclusive(idiom_rabi_loan loan, idiom_rabi_type type, idiom_rabi_visitor visit, void *context);
idiom_rabi_status idiom_rabi_end_loan(idiom_rabi_loan loan, idiom_rabi_type type);
/* Bridge to the owning translation unit's existing issue stack. Never returns. */
void idiom_rabi_raise(const char *name, const char *message);
#endif
