/* Exercise exactly the compiler-emitted Tree layout and helpers, not a hand-written substitute. */
#define main idiom_generated_main
#include TREE_GENERATED_C
#undef main
#include <assert.h>
static size_t heap_count(void) { size_t n=0; for (idiom_heap_node *p=idiom_heap;p;p=p->next) ++n; return n; }
static const char *label(int64_t v) { char buf[64]; int n=snprintf(buf,sizeof buf,"node-%" PRId64,v); assert(n>0 && (size_t)n<sizeof buf); char *p=idiom_alloc((size_t)n+1); memcpy(p,buf,(size_t)n+1); return p; }
static idiom_record_Tree chain(size_t depth) {
    idiom_record_Tree t={.f_value=0,.f_label=label(0)};
    for (size_t i=1;i<=depth;i++) { idiom_record_Tree *p=idiom_alloc(sizeof *p); *p=t; t=(idiom_record_Tree){.f_value=(int64_t)i,.f_label=label((int64_t)i),.f_children={p,1,1}}; }
    return t;
}
static idiom_record_Tree *leaf(idiom_record_Tree *t,size_t depth) { while(depth) { assert(t->f_value==(int64_t)depth && t->f_children.len==1 && t->f_label); t=&t->f_children.data[0]; --depth; } return t; }
static void trial(size_t depth) {
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    idiom_record_Tree a=chain(depth); idiom_gc_root(&a,idiom_gc_trace_record_Tree);
    idiom_record_Tree b=idiom_record_Tree_copy(a); idiom_gc_root(&b,idiom_gc_trace_record_Tree);
    idiom_record_Tree *x=leaf(&a,depth),*y=leaf(&b,depth); assert(x!=y); y->f_value=99; y->f_label=label(99);
    idiom_gc_collect(); assert(leaf(&a,depth)->f_value==0 && leaf(&b,depth)->f_value==99); assert(!strcmp(x->f_label,"node-0") && !strcmp(y->f_label,"node-99")); assert(heap_count()==3*depth+2);
    idiom_gc_root_restore(mark); idiom_gc_collect(); assert(heap_count()==0);
}
static void wide(void) {
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    idiom_record_Tree t=chain(0); idiom_gc_root(&t,idiom_gc_trace_record_Tree);
    for (size_t i=0;i<100;i++) { idiom_record_Tree a=chain(0); a.f_value=(int64_t)i; idiom_list_rec_Tree_append(&t.f_children,a); idiom_list_rec_Tree_append(&t.f_other,a); }
    idiom_record_Tree cp=idiom_record_Tree_copy(t); idiom_gc_root(&cp,idiom_gc_trace_record_Tree); idiom_gc_collect();
    assert(cp.f_children.len==100 && cp.f_other.len==100 && cp.f_children.data!=t.f_children.data && cp.f_other.data!=t.f_other.data);
    for(size_t i=0;i<100;i++) { assert(cp.f_children.data[i].f_value==(int64_t)i && cp.f_other.data[i].f_value==(int64_t)i); }
    idiom_gc_root_restore(mark); idiom_gc_collect(); assert(heap_count()==0);
}
/* Deliberately forge two finite views of one allocation in C. This tests
 * conservative marking across views, not user-visible alias construction. */
static void shared_views(void) {
    idiom_gc_root_node *mark=idiom_gc_root_mark();
    idiom_record_Tree *items=idiom_alloc(2*sizeof *items);
    items[0]=chain(0); items[1]=chain(4);
    idiom_record_Tree long_view={.f_label=label(10),.f_children={items,2,2}};
    idiom_record_Tree short_view={.f_label=label(20),.f_children={items,1,2}};
    idiom_gc_root(&long_view,idiom_gc_trace_record_Tree);
    idiom_gc_root(&short_view,idiom_gc_trace_record_Tree);
    idiom_gc_collect();
    assert(heap_count()==13);
    assert(!strcmp(leaf(&long_view.f_children.data[1],4)->f_label,"node-0"));
    idiom_gc_root_restore(mark); idiom_gc_collect(); assert(heap_count()==0);
}
int main(void) { for(size_t i=0;i<40;i++)trial(i); trial(4096);trial(16384);wide();shared_views();idiom_cleanup();puts("PASS 44 generated recursive helper controls");return 0; }
