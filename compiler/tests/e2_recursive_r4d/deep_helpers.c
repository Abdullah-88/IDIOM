/* Exercise the actual compiler-emitted specialization, not an alternate runtime. */
#define main idiom_generated_main
#include GENERATED_C
#undef main
#include <assert.h>
typedef idiom_record_Node__mono__integer Node;
static size_t heap_count(void) { size_t n=0; for (idiom_heap_node *p=idiom_heap;p;p=p->next) ++n; return n; }
static void trial(size_t depth) {
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    Node a={0};
    for(size_t i=1;i<=depth;++i) {
        Node *p=idiom_alloc(sizeof *p); *p=a;
        a=(Node){.f_value=(int64_t)i,.f_children={p,1,1}};
    }
    idiom_gc_root(&a,idiom_gc_trace_record_Node__mono__integer);
    Node b=idiom_record_Node__mono__integer_copy(a);
    idiom_gc_root(&b,idiom_gc_trace_record_Node__mono__integer);
    idiom_gc_collect();
    Node *x=&a,*y=&b;
    for(size_t i=depth;;--i) {
        assert(x->f_value==(int64_t)i && y->f_value==(int64_t)i);
        if(!i) break;
        assert(x->f_children.len==1 && y->f_children.len==1 && x->f_children.data!=y->f_children.data);
        x=x->f_children.data; y=y->f_children.data;
    }
    y->f_value=999; assert(x->f_value==0);
    idiom_gc_root_restore(mark); idiom_gc_collect(); assert(heap_count()==0);
}
int main(void) {
    for(size_t i=0;i<40;i++) trial(i);
    trial(4096); trial(16384);
    idiom_cleanup(); puts("PASS 42 generic recursive helper controls"); return 0;
}
