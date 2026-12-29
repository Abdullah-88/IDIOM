#ifndef IDIOM_RESOURCE_ABI_IMPL_H
#define IDIOM_RESOURCE_ABI_IMPL_H
/* Include in EXACTLY ONE translation unit, the one owning the existing
 * idiom_stage0_runtime.h TLS. Other objects include only the public ABI. */
#include "idiom_stage0_runtime.h"
#include "idiom_resource_abi.h"
#ifndef IDIOM_RABI_ALLOC
#define IDIOM_RABI_ALLOC(n,s) calloc((n),(s))
#endif
struct idiom_rabi_slot {
    idiom_rabi_type type;
    uint64_t ticket, order;
    void *payload;
    idiom_rabi_disposer dispose;
    idiom_rabi_tracer trace;
    bool view;
    size_t loan_depth;
    uint64_t leases[IDIOM_RABI_MAX_REBORROWS];
};
struct idiom_rabi_state {
    struct idiom_resource node; /* node must be first: old runtime frees node */
    idiom_rabi_frame id, caller;
    size_t count;
    uint64_t sequence;
    size_t result_destination;
    idiom_rabi_type result_type; /* zero for legacy unreserved entry */
    struct idiom_rabi_slot slots[IDIOM_RABI_MAX_SLOTS];
};
static void idiom_rabi_trace_frame(const void *opaque) {
    const struct idiom_rabi_state *f=opaque;
    for (size_t i=0;i<f->count;++i)
        if (f->slots[i].ticket && f->slots[i].trace) f->slots[i].trace(f->slots[i].payload);
}
static void idiom_rabi_drop(struct idiom_rabi_slot *s) {
    void *value = s->payload;
    idiom_rabi_disposer dispose = s->view ? NULL : s->dispose;
    s->view=false;
    bool managed = s->trace != NULL;
    s->loan_depth=0; memset(s->leases,0,sizeof s->leases);
    s->payload=NULL; s->dispose=NULL; s->trace=NULL; s->ticket=0; s->order=0;
    if (dispose && managed) {
        struct idiom_runtime_context *ctx = pthread_getspecific(idiom_context_key);
        if (!ctx || ctx->in_resource_callback) idiom_panic("invalid managed ABI callback context");
        ctx->in_resource_callback=true;
        dispose(value);
        ctx->in_resource_callback=false;
    } else if (dispose) dispose(value);
}
static void idiom_rabi_dispose_frame(void *opaque) {
    struct idiom_rabi_state *f=opaque;
    /* Descending acquisition order even when lexical slots are reused. */
    for (;;) {
        struct idiom_rabi_slot *last=NULL;
        for (size_t i=0;i<f->count;++i)
            if (f->slots[i].ticket && (!last || f->slots[i].order>last->order)) last=&f->slots[i];
        if (!last) break;
        idiom_rabi_drop(last);
    }
}
static struct idiom_rabi_state *idiom_rabi_state_at(struct idiom_resource *node) {
    return node && node->dispose==idiom_rabi_dispose_frame ? node->value : NULL;
}
static struct idiom_rabi_state *idiom_rabi_current(idiom_rabi_frame id) {
    struct idiom_rabi_state *f=idiom_rabi_state_at(idiom_context_current()->resources);
    return f && f->id==id ? f : NULL;
}
static struct idiom_rabi_slot *idiom_rabi_slot_at(struct idiom_rabi_state *f,size_t i,idiom_rabi_type type) {
    return f && i<f->count && type && f->slots[i].type==type ? &f->slots[i] : NULL;
}
static struct idiom_rabi_slot *idiom_rabi_resolve(struct idiom_rabi_state *f,idiom_rabi_owner h,idiom_rabi_type type) {
    struct idiom_rabi_slot *s=idiom_rabi_slot_at(f,h.slot,type);
    return s && f->id==h.frame && h.ticket && s->ticket==h.ticket && s->order==h.generation ? s : NULL;
}
static bool idiom_rabi_types_valid(const idiom_rabi_type *types,size_t n) {
    if (n>IDIOM_RABI_MAX_SLOTS || (n && !types)) return false;
    for (size_t i=0;i<n;++i) if (!types[i]) return false;
    return true;
}
static struct idiom_rabi_state *idiom_rabi_prepare(const idiom_rabi_type *types,size_t n,idiom_rabi_frame parent) {
    struct idiom_rabi_state *f=IDIOM_RABI_ALLOC(1,sizeof *f);
    if (!f) return NULL;
    f->id=idiom_ticket_new(); f->caller=parent; f->count=n;
    f->node.dispose=idiom_rabi_dispose_frame; f->node.value=f; f->node.trace=idiom_rabi_trace_frame;
    for (size_t i=0;i<n;++i) f->slots[i].type=types[i];
    return f;
}
static void idiom_rabi_link(struct idiom_rabi_state *f) {
    struct idiom_runtime_context *ctx=idiom_context_current();
    f->node.next=ctx->resources; ctx->resources=&f->node;
}
static void idiom_rabi_move(struct idiom_rabi_state *to,struct idiom_rabi_slot *dest,struct idiom_rabi_slot *src) {
    /* No allocation, callbacks, or issue dispatch in the commitment region. */
    dest->ticket=src->ticket; dest->payload=src->payload; dest->dispose=src->dispose; dest->trace=src->trace;
    dest->order=++to->sequence;
    src->ticket=0; src->order=0; src->payload=NULL; src->dispose=NULL; src->trace=NULL;
}
static bool idiom_rabi_can_pop(struct idiom_rabi_state *f) {
    for (size_t i=0;i<f->count;++i) if (f->slots[i].loan_depth) return false;
    for (struct idiom_issue_frame *h=idiom_issue_top;h;h=h->previous)
        if (h->resources==&f->node) return false;
    return true;
}
idiom_rabi_status idiom_rabi_open(const idiom_rabi_type *types,size_t count,idiom_rabi_frame *out) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    if (!out || !idiom_rabi_types_valid(types,count)) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *parent=idiom_rabi_state_at(idiom_context_current()->resources);
    struct idiom_rabi_state *f=idiom_rabi_prepare(types,count,parent?parent->id:0);
    if (!f) return IDIOM_RABI_NOMEM;
    idiom_rabi_link(f); *out=f->id; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_enter_modes(uint64_t views,idiom_rabi_frame caller,const idiom_rabi_arg *args,size_t argc,
        const idiom_rabi_type *types,size_t count,size_t destination,idiom_rabi_type result_type,idiom_rabi_frame *out) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *p=idiom_rabi_current(caller);
    struct idiom_rabi_slot *sources[IDIOM_RABI_MAX_SLOTS];
    if (!p || !out || !idiom_rabi_types_valid(types,count) || argc>count || (argc && !args)) return IDIOM_RABI_INVALID;
    if(argc<64 && (views>>argc))return IDIOM_RABI_INVALID;
    for (size_t i=0;i<argc;++i) {
        if (args[i].type!=types[i]) return IDIOM_RABI_INVALID;
        sources[i]=idiom_rabi_resolve(p,args[i].owner,args[i].type);
        if (!sources[i]) return IDIOM_RABI_INVALID;
        if (sources[i]->loan_depth || (sources[i]->view && !(views&(UINT64_C(1)<<i)))) return IDIOM_RABI_BUSY;
        for (size_t j=0;j<i;++j) if (sources[i]==sources[j]) return IDIOM_RABI_INVALID;
    }
    if (result_type) {
        struct idiom_rabi_slot *d=idiom_rabi_slot_at(p,destination,result_type);
        if (!d) return IDIOM_RABI_INVALID;
        if (p->sequence==UINT64_MAX || d->loan_depth) return IDIOM_RABI_BUSY;
        if (d->ticket) {
            bool consumed=false;
            for (size_t i=0;i<argc;++i) if (sources[i]==d && !(views&(UINT64_C(1)<<i))) consumed=true;
            if (!consumed) return IDIOM_RABI_BUSY;
        }
    }
    struct idiom_rabi_state *f=idiom_rabi_prepare(types,count,caller);
    if (!f) return IDIOM_RABI_NOMEM;
    f->result_destination=destination; f->result_type=result_type;
    idiom_rabi_link(f);
    /* The parent frame is suspended until this child is popped. Only
       consuming arguments transfer their disposer to the new frame. */
    for(size_t i=0;i<argc;i++){
        if(views&(UINT64_C(1)<<i)){
            f->slots[i]=*sources[i];
            f->slots[i].view=true;
            f->slots[i].order=++f->sequence;
        }else idiom_rabi_move(f,&f->slots[i],sources[i]);
    }
    *out=f->id; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_enter(idiom_rabi_frame caller,const idiom_rabi_arg *args,size_t argc,
        const idiom_rabi_type *types,size_t count,idiom_rabi_frame *out) {
    return idiom_rabi_enter_modes(0,caller,args,argc,types,count,0,0,out);
}
idiom_rabi_status idiom_rabi_enter_result(idiom_rabi_frame caller,const idiom_rabi_arg *args,size_t argc,
        const idiom_rabi_type *types,size_t count,size_t destination,idiom_rabi_type result_type,idiom_rabi_frame *out) {
    if (!result_type) return IDIOM_RABI_INVALID;
    return idiom_rabi_enter_modes(0,caller,args,argc,types,count,destination,result_type,out);
}
/* Bridge a native acquisition slot to an ABI callee frame. The existing
 * lexical node MUST remain as a tombstone for saved issue marks and plans. */
static idiom_rabi_status idiom_rabi_enter_planned_file_impl(uint64_t ticket,uint64_t site,
        int64_t precommit_origin,int64_t postcommit_origin,bool staged,idiom_rabi_owner *out) {
    struct idiom_runtime_context *ctx=idiom_context_current();
    struct idiom_issue_frame *plan=idiom_issue_top;
    struct idiom_resource *node=ctx->resources;
    if (ctx->in_resource_callback || !out || !ticket || !site || site>idiom_resource_site_mask() ||
        !plan || !plan->resource_plan_active || !plan->resource_exit_active || plan->resource_exit_checked ||
        plan->resource_plan_count!=1 || !plan->resource_exact_exception || plan->resource_exception_origin<0 ||
        !node || node==plan->resources || node->planned_site!=site || node->dispose!=idiom_file_resource_dispose)
        return IDIOM_RABI_INVALID;
    struct idiom_file_resource *src=node->value;
    if (!src || src->ticket!=ticket || src->fd<0) return IDIOM_RABI_INVALID;
    (void)idiom_issue_resource_plan_check(plan);
    /* Both profiles require a normal and an exact postcommit consumed row.
     * The staged profile additionally requires an exact precommit live row. */
    if (staged) {
        if (precommit_origin<0 || postcommit_origin<0 || precommit_origin==postcommit_origin ||
            plan->resource_exception_origin!=precommit_origin) return IDIOM_RABI_INVALID;
        for (struct idiom_issue_frame *f=plan->previous;f;f=f->previous)
            if (f->resource_plan_active && f->resource_exact_exception && !f->resource_exit_checked)
                return IDIOM_RABI_INVALID;
    } else postcommit_origin=plan->resource_exception_origin;
    bool normal=false, exceptional=false, precommit=false;
    for (size_t i=0;i<plan->resource_exit_count;++i) {
        if (plan->resource_exact_owner_sites && plan->resource_exit_owner_sites[i]!=0) continue;
        unsigned state=plan->resource_exit_rows[i];
        unsigned mode=plan->resource_exit_modes[i];
        if (state==4 && mode==0) normal=true;
        if (mode!=1 || strcmp(plan->resource_exit_issues[i],"FileResourceFailure")) continue;
        int64_t origin=plan->resource_exit_origins[i];
        if (state==4 && origin==postcommit_origin) exceptional=true;
        if (state==2 && origin==precommit_origin) precommit=true;
    }
    if (!normal || !exceptional || (staged && !precommit)) return IDIOM_RABI_INVALID;
    const idiom_rabi_type types[]={IDIOM_RABI_FILE_TYPE};
    struct idiom_rabi_state *child=idiom_rabi_prepare(types,1,0);
    if (!child) return IDIOM_RABI_NOMEM;
    struct idiom_file_resource *box=IDIOM_RABI_ALLOC(1,sizeof *box);
    if (!box) { free(child); return IDIOM_RABI_NOMEM; }
    uint64_t new_ticket=idiom_ticket_new();
    struct idiom_rabi_slot *dest=&child->slots[0];
    /* No throwing operations, allocation, or user callbacks after this point. */
    box->fd=src->fd; box->ticket=new_ticket;
    dest->payload=box; dest->dispose=idiom_file_resource_dispose;
    dest->ticket=new_ticket; dest->order=++child->sequence;
    src->fd=-1;
    idiom_rabi_link(child);
    if (staged) plan->resource_exception_origin=postcommit_origin;
    *out=(idiom_rabi_owner){child->id,0,new_ticket,dest->order};
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_enter_planned_file(uint64_t ticket,uint64_t site,idiom_rabi_owner *out) {
    return idiom_rabi_enter_planned_file_impl(ticket,site,0,0,false,out);
}
idiom_rabi_status idiom_rabi_enter_planned_file_staged(uint64_t ticket,uint64_t site,
        int64_t precommit_origin,int64_t postcommit_origin,idiom_rabi_owner *out) {
    return idiom_rabi_enter_planned_file_impl(ticket,site,precommit_origin,postcommit_origin,true,out);
}
/* All-or-nothing lexical-to-ABI entry, independent of argument order. */
idiom_rabi_status idiom_rabi_enter_planned_files_staged(const uint64_t *tickets,
        const uint64_t *sites,size_t count,int64_t precommit_origin,
        int64_t postcommit_origin,idiom_rabi_owner *out) {
    struct idiom_runtime_context *ctx=idiom_context_current();
    struct idiom_issue_frame *plan=idiom_issue_top;
    struct idiom_file_resource *sources[IDIOM_RABI_MAX_SLOTS]={0};
    struct idiom_file_resource *boxes[IDIOM_RABI_MAX_SLOTS]={0};
    idiom_rabi_type types[IDIOM_RABI_MAX_SLOTS];
    if (ctx->in_resource_callback || !tickets || !sites || !out || count<2 ||
        count>IDIOM_RABI_MAX_SLOTS || !plan || !plan->resource_plan_active ||
        !plan->resource_exit_active || plan->resource_exit_checked ||
        !plan->resource_exact_exception || plan->resource_plan_count!=count ||
        precommit_origin<0 || postcommit_origin<0 || precommit_origin==postcommit_origin ||
        plan->resource_exception_origin!=precommit_origin) return IDIOM_RABI_INVALID;
    for (struct idiom_issue_frame *f=plan->previous;f;f=f->previous)
        if (f->resource_plan_active && f->resource_exact_exception && !f->resource_exit_checked)
            return IDIOM_RABI_INVALID;
    /* Prevalidate the exact lexical prefix, rather than invoking a plan-check
     * panic on malformed bridge inputs. No additional nodes are admitted. */
    struct idiom_resource *node=ctx->resources;
    for (size_t j=0;j<count;++j) {
        if (!node || node==plan->resources || !node->planned_site ||
            node->planned_site>idiom_resource_site_mask() ||
            node->planned_site!=plan->resource_plan[j] ||
            node->dispose!=idiom_file_resource_dispose) return IDIOM_RABI_INVALID;
        struct idiom_file_resource *src=node->value;
        if (!src || !src->ticket || src->fd<0) return IDIOM_RABI_INVALID;
        size_t k=0;
        while (k<count && sites[k]!=node->planned_site) ++k;
        if (k==count || sources[k] || tickets[k]!=src->ticket) return IDIOM_RABI_INVALID;
        for (size_t l=0;l<count;++l)
            if (sources[l] && (sources[l]->ticket==src->ticket || sources[l]->fd==src->fd))
                return IDIOM_RABI_INVALID;
        sources[k]=src; types[k]=IDIOM_RABI_FILE_TYPE;
        node=node->next;
    }
    if (node!=plan->resources) return IDIOM_RABI_INVALID;
    for (size_t k=0;k<count;++k) if (!sources[k]) return IDIOM_RABI_INVALID;
    bool normal=false,precommit=false,postcommit=false;
    for (size_t i=0;i<plan->resource_exit_count;++i) {
        bool live=true,consumed=true,plain=true;
        for (size_t j=0;j<count;++j) {
            size_t col=i*count+j;
            live=live && plan->resource_exit_rows[col]==2;
            consumed=consumed && plan->resource_exit_rows[col]==4;
            plain=plain && (!plan->resource_exact_owner_sites || plan->resource_exit_owner_sites[col]==0);
        }
        if (!plain) continue;
        if (consumed && plan->resource_exit_modes[i]==0) normal=true;
        if (plan->resource_exit_modes[i]!=1 || strcmp(plan->resource_exit_issues[i],"FileResourceFailure")) continue;
        if (live && plan->resource_exit_origins[i]==precommit_origin) precommit=true;
        if (consumed && plan->resource_exit_origins[i]==postcommit_origin) postcommit=true;
    }
    if (!normal || !precommit || !postcommit) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *child=idiom_rabi_prepare(types,count,0);
    if (!child) return IDIOM_RABI_NOMEM;
    for (size_t i=0;i<count;++i) {
        boxes[i]=IDIOM_RABI_ALLOC(1,sizeof *boxes[i]);
        if (!boxes[i]) {
            for (size_t j=0;j<i;++j) free(boxes[j]);
            free(child); return IDIOM_RABI_NOMEM;
        }
    }
    /* Reserve tickets and construct child slots before mutating any owner. */
    for (size_t i=0;i<count;++i) {
        struct idiom_rabi_slot *dest=&child->slots[i];
        boxes[i]->fd=sources[i]->fd; boxes[i]->ticket=idiom_ticket_new();
        dest->payload=boxes[i]; dest->dispose=idiom_file_resource_dispose;
        dest->ticket=boxes[i]->ticket; dest->order=++child->sequence;
    }
    /* Commitment: no allocation, callbacks, or checked issues. Lexical
     * nodes stay in place as tombstones for saved issue frame boundaries. */
    for (size_t i=0;i<count;++i) sources[i]->fd=-1;
    idiom_rabi_link(child);
    plan->resource_exception_origin=postcommit_origin;
    for (size_t i=0;i<count;++i)
        out[i]=(idiom_rabi_owner){child->id,i,child->slots[i].ticket,child->slots[i].order};
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_file_open(idiom_rabi_frame frame,size_t slot,
        const char *path,idiom_rabi_owner *out) {
    if (idiom_context_current()->in_resource_callback || !path || !out) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *f=idiom_rabi_current(frame);
    struct idiom_rabi_slot *s=idiom_rabi_slot_at(f,slot,IDIOM_RABI_FILE_TYPE);
    if (!s) return IDIOM_RABI_INVALID;
    if (s->ticket || s->loan_depth || f->sequence==UINT64_MAX) return IDIOM_RABI_BUSY;
    struct idiom_file_resource *box=IDIOM_RABI_ALLOC(1,sizeof *box);
    if (!box) return IDIOM_RABI_NOMEM;
    int fd;
    do { fd=open(path,O_RDONLY|O_CLOEXEC); } while(fd<0 && errno==EINTR);
    if (fd<0) { free(box); idiom_issue_raise("FileResourceFailure","cannot open file"); return IDIOM_RABI_INVALID; }
    box->fd=fd; box->ticket=idiom_ticket_new();
    s->payload=box; s->dispose=idiom_file_resource_dispose;
    s->ticket=box->ticket; s->order=++f->sequence;
    *out=(idiom_rabi_owner){frame,slot,s->ticket,s->order};
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_file_read_byte(idiom_rabi_owner owner,int64_t *out) {
    if (idiom_context_current()->in_resource_callback || !out) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_resolve(idiom_rabi_current(owner.frame),owner,IDIOM_RABI_FILE_TYPE);
    if (!s || s->dispose!=idiom_file_resource_dispose || !s->payload) return IDIOM_RABI_INVALID;
    if (s->loan_depth) return IDIOM_RABI_BUSY;
    struct idiom_file_resource *box=s->payload;
    if (box->fd<0 || box->ticket!=owner.ticket) return IDIOM_RABI_INVALID;
    unsigned char byte;
    ssize_t n;
    do { n=read(box->fd,&byte,1); } while(n<0 && errno==EINTR);
    if(n<0) { idiom_issue_raise("FileResourceFailure","cannot read byte"); return IDIOM_RABI_INVALID; }
    *out=n==0?-1:(int64_t)byte;
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_file_close(idiom_rabi_owner owner) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_resolve(idiom_rabi_current(owner.frame),owner,IDIOM_RABI_FILE_TYPE);
    if (s && s->view) return IDIOM_RABI_BUSY;
    if (!s || s->dispose!=idiom_file_resource_dispose || !s->payload) return IDIOM_RABI_INVALID;
    if (s->loan_depth) return IDIOM_RABI_BUSY;
    struct idiom_file_resource *box=s->payload;
    if (box->fd<0 || box->ticket!=owner.ticket) return IDIOM_RABI_INVALID;
    int fd=box->fd;
    box->fd=-1; /* invalidate payload before disposer; Linux close is never retried */
    idiom_rabi_drop(s); /* clear owner slot and free descriptor box, without closing fd */
    if (close(fd)) { idiom_issue_raise("FileResourceFailure","cannot close file"); return IDIOM_RABI_INVALID; }
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_adopt(idiom_rabi_frame id,size_t slot,idiom_rabi_type type,
        void *payload,idiom_rabi_disposer dispose,idiom_rabi_owner *out) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *f=idiom_rabi_current(id);
    struct idiom_rabi_slot *s=idiom_rabi_slot_at(f,slot,type);
    if (!s || !payload || !dispose || !out || type==IDIOM_RABI_FILE_TYPE) return IDIOM_RABI_INVALID;
    if (s->ticket || f->sequence==UINT64_MAX) return IDIOM_RABI_BUSY;
    s->ticket=idiom_ticket_new(); s->order=++f->sequence; s->payload=payload; s->dispose=dispose;
    *out=(idiom_rabi_owner){id,slot,s->ticket,s->order}; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_adopt_managed(idiom_rabi_frame id,size_t slot,idiom_rabi_type type,
        void *payload,idiom_rabi_disposer dispose,idiom_rabi_tracer trace,idiom_rabi_owner *out) {
    if (!trace) return IDIOM_RABI_INVALID;
    idiom_rabi_status result=idiom_rabi_adopt(id,slot,type,payload,dispose,out);
    if (result==IDIOM_RABI_OK) idiom_rabi_current(id)->slots[slot].trace=trace;
    return result;
}
idiom_rabi_status idiom_rabi_get(idiom_rabi_frame id,size_t slot,idiom_rabi_type type,idiom_rabi_owner *out) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_slot_at(idiom_rabi_current(id),slot,type);
    if (!s || !s->ticket || !out) return IDIOM_RABI_INVALID;
    *out=(idiom_rabi_owner){id,slot,s->ticket,s->order}; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_release(idiom_rabi_owner owner,idiom_rabi_type type) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_resolve(idiom_rabi_current(owner.frame),owner,type);
    if (s && s->view) return IDIOM_RABI_BUSY;
    if (!s) return IDIOM_RABI_INVALID;
    if (s->loan_depth) return IDIOM_RABI_BUSY;
    idiom_rabi_drop(s); return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_finish(idiom_rabi_frame id) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *f=idiom_rabi_current(id);
    if (!f) return IDIOM_RABI_INVALID;
    if (!idiom_rabi_can_pop(f)) return IDIOM_RABI_BUSY;
    idiom_resources_restore(idiom_context_current(),f->node.next); return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_return(idiom_rabi_owner owner,idiom_rabi_type type,
        idiom_rabi_frame caller,size_t destination,idiom_rabi_owner *out) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *f=idiom_rabi_current(owner.frame);
    struct idiom_rabi_slot *s=idiom_rabi_resolve(f,owner,type);
    if (s && s->view) return IDIOM_RABI_BUSY;
    if (!s || !out || f->caller!=caller) return IDIOM_RABI_INVALID;
    if (f->result_type && (type!=f->result_type || destination!=f->result_destination)) return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *p=idiom_rabi_state_at(f->node.next);
    if (!p || p->id!=caller) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *d=idiom_rabi_slot_at(p,destination,type);
    if (!d) return IDIOM_RABI_INVALID;
    if (d->ticket || p->sequence==UINT64_MAX || !idiom_rabi_can_pop(f)) return IDIOM_RABI_BUSY;
    uint64_t ticket=s->ticket;
    idiom_rabi_move(p,d,s);
    idiom_resources_restore(idiom_context_current(),&p->node);
    *out=(idiom_rabi_owner){caller,destination,ticket,d->order}; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_replace_group(const idiom_rabi_owner *values,idiom_rabi_owner *const *targets,const idiom_rabi_type *families,size_t n){
    if(!families)return IDIOM_RABI_INVALID;
    if(!values||!targets||!n||n>64||idiom_context_current()->in_resource_callback)return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *f=idiom_rabi_current(values[0].frame);
    if(!f||f->result_type||!f->caller)return IDIOM_RABI_INVALID;
    struct idiom_rabi_state *p=idiom_rabi_state_at(f->node.next);
    struct idiom_rabi_slot *s[64],*d[64];
    if(!p||p->id!=f->caller||p->sequence>UINT64_MAX-n||!idiom_rabi_can_pop(f))return IDIOM_RABI_BUSY;
    for(size_t i=0;i<n;i++){
        if(!targets[i]||targets[i]->frame!=p->id||values[i].frame!=f->id)return IDIOM_RABI_INVALID;
        s[i]=idiom_rabi_resolve(f,values[i],families[i]);
        d[i]=idiom_rabi_resolve(p,*targets[i],families[i]);
        if(!s[i]||!d[i]||s[i]->view||d[i]->view||s[i]->loan_depth||d[i]->loan_depth)return IDIOM_RABI_BUSY;
        for(size_t j=0;j<i;j++)if(s[i]==s[j]||d[i]==d[j])return IDIOM_RABI_INVALID;
    }
    for(size_t i=0;i<n;i++){
        idiom_rabi_drop(d[i]);
        idiom_rabi_move(p,d[i],s[i]);
        *targets[i]=(idiom_rabi_owner){p->id,targets[i]->slot,d[i]->ticket,d[i]->order};
    }
    idiom_resources_restore(idiom_context_current(),&p->node);
    return IDIOM_RABI_OK;
}
static idiom_rabi_status idiom_rabi_replace84(const idiom_rabi_owner *values,idiom_rabi_owner *const *targets,size_t n){
    idiom_rabi_type families[64];
    if(n>64)return IDIOM_RABI_INVALID;
    for(size_t i=0;i<n;i++)families[i]=IDIOM_RABI_FILE_TYPE;
    return idiom_rabi_replace_group(values,targets,families,n);
}
static idiom_rabi_status idiom_rabi_replace83(idiom_rabi_owner value,idiom_rabi_owner *target){
    return idiom_rabi_replace84(&value,&target,1);
}
static struct idiom_rabi_slot *idiom_rabi_active_loan(idiom_rabi_loan loan, idiom_rabi_type type) {
    struct idiom_rabi_slot *s=idiom_rabi_resolve(idiom_rabi_current(loan.owner.frame),loan.owner,type);
    return s && s->loan_depth && loan.lease && s->leases[s->loan_depth-1]==loan.lease ? s : NULL;
}
idiom_rabi_status idiom_rabi_borrow_exclusive(idiom_rabi_owner owner, idiom_rabi_type type, idiom_rabi_loan *out) {
    if (idiom_context_current()->in_resource_callback || !out) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_resolve(idiom_rabi_current(owner.frame),owner,type);
    if (!s) return IDIOM_RABI_INVALID;
    if (s->loan_depth) return IDIOM_RABI_BUSY;
    uint64_t lease=idiom_ticket_new(); s->leases[0]=lease; s->loan_depth=1;
    *out=(idiom_rabi_loan){owner,lease}; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_reborrow_exclusive(idiom_rabi_loan parent, idiom_rabi_type type, idiom_rabi_loan *out) {
    if (idiom_context_current()->in_resource_callback || !out) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_active_loan(parent,type);
    if (!s) return IDIOM_RABI_INVALID;
    if (s->loan_depth==IDIOM_RABI_MAX_REBORROWS) return IDIOM_RABI_BUSY;
    uint64_t lease=idiom_ticket_new(); s->leases[s->loan_depth++]=lease;
    *out=(idiom_rabi_loan){parent.owner,lease}; return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_visit_exclusive(idiom_rabi_loan loan, idiom_rabi_type type, idiom_rabi_visitor visit, void *context) {
    struct idiom_runtime_context *ctx=idiom_context_current();
    if (ctx->in_resource_callback || !visit) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_active_loan(loan,type);
    if (!s) return IDIOM_RABI_INVALID;
    ctx->in_resource_callback=true; visit(s->payload,context); ctx->in_resource_callback=false;
    return IDIOM_RABI_OK;
}
idiom_rabi_status idiom_rabi_end_loan(idiom_rabi_loan loan, idiom_rabi_type type) {
    if (idiom_context_current()->in_resource_callback) return IDIOM_RABI_INVALID;
    struct idiom_rabi_slot *s=idiom_rabi_active_loan(loan,type);
    if (!s) return IDIOM_RABI_INVALID;
    s->leases[--s->loan_depth]=0; return IDIOM_RABI_OK;
}
void idiom_rabi_raise(const char *name,const char *message) {
    idiom_issue_raise(name,message);
    abort();
}
#endif
